"""Transfer files through Bambu Studio's official FT API; cannot start a print.

The vendor SDK owns process-global threads. Run this as a separate short-lived
process: it saves a JSON receipt, closes its sockets, and exits without invoking
the SDK's unstable global destructors. Native output is discarded because it can
contain credential-bearing URLs. The secret is read only from --secret-file.

Public API sources: BambuStudio/src/slic3r/Utils/FileTransferUtils.hpp,
FileTransferObject.cpp, NetworkAgent.hpp, and GUI/SendToPrinter.cpp.
"""
import argparse
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import select
import socket
import threading
import time
from urllib.parse import urlencode
import zipfile


class JobResult(C.Structure):
    _fields_ = [('ec', C.c_int), ('resp_ec', C.c_int), ('json', C.c_void_p),
                ('bin', C.c_void_p), ('bin_size', C.c_uint32)]


class LocalTransport:
    """Bind only the printer connection to the selected LAN interface."""
    def __init__(self, host, interface):
        self.host, self.interface = host, interface
        self.stop = threading.Event()
        self.connections = []
        self.listener = socket.socket()
        self.listener.bind(('127.0.0.1', 0))
        self.listener.listen(4)
        self.listener.settimeout(0.5)
        self.port = self.listener.getsockname()[1]
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while not self.stop.is_set():
            try:
                connection, _ = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=self.forward, args=(connection,), daemon=True).start()

    def forward(self, local):
        remote = socket.socket()
        remote.settimeout(10)
        try:
            if self.interface:
                remote.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, self.interface.encode() + b'\0')
            remote.connect((self.host, 6000))
            self.connections.extend((local, remote))
            while not self.stop.is_set():
                ready, _, _ = select.select([local, remote], [], [], 0.5)
                for source in ready:
                    data = source.recv(65536)
                    if not data:
                        return
                    (remote if source is local else local).sendall(data)
        except OSError:
            # The FT API reports the corresponding connection/transfer failure.
            pass
        finally:
            local.close()
            remote.close()

    def close(self):
        self.stop.set()
        self.listener.close()
        for connection in self.connections:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            connection.close()


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', required=True)
    parser.add_argument('--interface')
    parser.add_argument('--plugin-dir', type=Path, required=True)
    parser.add_argument('--bootstrap-library', type=Path, required=True)
    parser.add_argument('--secret-file', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('capabilities')
    listing = actions.add_parser('list')
    listing.add_argument('--storage', choices=['emmc', 'udisk'], default='emmc')
    upload = actions.add_parser('upload')
    upload.add_argument('file', type=Path)
    upload.add_argument('--storage', choices=['emmc', 'udisk'], default='emmc')
    download = actions.add_parser('download')
    download.add_argument('remote_path')
    download.add_argument('destination', type=Path)
    download.add_argument('--expected-sha256', required=True)
    return parser.parse_args()


def run(args, receipt, save):
    secret = args.secret_file.read_text().strip()
    if not secret or len(secret) > 64:
        raise ValueError('Invalid access-code input length')
    transport = None
    try:
        request = {'cmd_type': 7}
        if args.action == 'list':
            request = {'cmd_type': 1, 'type': 'model', 'storage': args.storage, 'api_version': 2, 'notify': 'DETAIL'}
        elif args.action == 'upload':
            local = args.file.resolve(strict=True)
            with zipfile.ZipFile(local) as archive:
                if archive.testzip() or 'Metadata/plate_1.gcode' not in archive.namelist():
                    raise ValueError('Upload must be a sliced, intact 3MF archive')
            digest = hashlib.sha256(local.read_bytes()).hexdigest()
            name = local.stem + '_' + digest[:10] + '.3mf'
            request = {'cmd_type': 5, 'dest_storage': args.storage, 'dest_name': name, 'file_path': str(local)}
            receipt.update(sha256=digest, bytes=local.stat().st_size, remote_name=name)
        elif args.action == 'download':
            if args.destination.exists():
                raise FileExistsError('Refusing to overwrite an existing download destination')
            request = {'cmd_type': 4, 'path': args.remote_path, 'is_mem_file': False}
        if request['cmd_type'] not in (1, 4, 5, 7):
            raise ValueError('Only file transfer and read-only storage operations are allowed')
        receipt['request'] = request
        save('initializing')
        library_path = args.plugin_dir.resolve() / 'libbambu_networking.so'
        lib = C.CDLL(str(library_path))
        bootstrap = C.CDLL(str(args.bootstrap_library.resolve()))
        bootstrap.init_network.argtypes = [C.c_char_p, C.c_char_p]
        bootstrap.init_network.restype = C.c_void_p
        state_dir = args.report.resolve().parent / 'native-sdk-state'
        state_dir.mkdir(mode=0o700, exist_ok=True)
        agent = bootstrap.init_network(str(library_path).encode(), str(state_dir).encode())
        if not agent:
            raise RuntimeError('Could not initialize the official network module')

        def function(name, arguments, result=C.c_int):
            method = getattr(lib, name)
            method.argtypes, method.restype = arguments, result
            return method

        abi = function('ft_abi_version', [])
        create = function('ft_tunnel_create', [C.c_char_p, C.POINTER(C.c_void_p)])
        connect = function('ft_tunnel_sync_connect', [C.c_void_p])
        create_job = function('ft_job_create', [C.c_char_p, C.POINTER(C.c_void_p)])
        start_job = function('ft_tunnel_start_job', [C.c_void_p, C.c_void_p])
        get_result = function('ft_job_get_result', [C.c_void_p, C.c_uint32, C.POINTER(JobResult)])
        free_result = function('ft_job_result_destroy', [C.POINTER(JobResult)], None)
        receipt['abi_version'] = abi()
        if receipt['abi_version'] != 1:
            raise RuntimeError('Unsupported file transfer ABI')
        transport = LocalTransport(args.host, args.interface)
        url = 'bambu:///local/127.0.0.1?' + urlencode({'port': transport.port, 'user': 'bblp', 'passwd': secret})
        tunnel, job = C.c_void_p(), C.c_void_p()
        for name, call in [
            ('create_tunnel', lambda: create(url.encode(), C.byref(tunnel))),
            ('connect', lambda: connect(tunnel)),
            ('create_job', lambda: create_job(json.dumps(request).encode(), C.byref(job))),
            ('start_file_job', lambda: start_job(tunnel, job)),
        ]:
            save(name)
            status = call()
            receipt[name + '_rc'] = status
            if status != 0:
                raise RuntimeError(f'{name} returned {status}')
        result = JobResult()
        save('receiving_result')
        receipt['wait_rc'] = get_result(job, 40000, C.byref(result))
        receipt.update(ec=result.ec, resp_ec=result.resp_ec)
        if receipt['wait_rc'] != 0 or result.ec != 0 or result.resp_ec != 0:
            raise RuntimeError('File transfer failed; see result codes in receipt')
        if result.json:
            receipt['response'] = json.loads(C.string_at(result.json).decode().replace(secret, '[redacted]'))
        if args.action == 'download':
            if not result.bin or not result.bin_size:
                raise RuntimeError('Download returned no file bytes')
            data = C.string_at(result.bin, result.bin_size)
            digest = hashlib.sha256(data).hexdigest()
            if digest != args.expected_sha256.lower():
                raise RuntimeError('Downloaded file SHA256 does not match the original')
            with args.destination.open('xb') as stream:
                stream.write(data)
            receipt.update(sha256=digest, bytes=len(data), verified=True, destination=str(args.destination))
        free_result(C.byref(result))
        receipt['success'] = True
    except Exception as error:
        receipt['error'] = (type(error).__name__ + ': ' + str(error)).replace(secret, '[redacted]')
    finally:
        if transport:
            transport.close()


if __name__ == '__main__':
    args = parse_arguments()
    os.umask(0o077)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    receipt = {'action': args.action, 'success': False, 'print_command_sent': False}

    def save(stage):
        receipt.update(stage=stage, updated_unix=time.time())
        args.report.write_text(json.dumps(receipt, indent=2) + '\n')

    save('starting')
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    os.dup2(null, 2)
    os.close(null)
    try:
        run(args, receipt, save)
    except Exception as error:
        # A failure before reading the secret has no native response to expose.
        receipt['error'] = type(error).__name__
    save('finished')
    os._exit(0 if receipt['success'] else 1)
