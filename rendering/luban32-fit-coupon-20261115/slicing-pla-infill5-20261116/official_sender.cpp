// C ABI adapter to the public BambuStudio NetworkAgent API. No SDK patching.
#include <dlfcn.h>
#include <functional>
#include <string>
#include "bambu_networking-2.8.2.61.hpp"

static void* module;
template<class T> T api(const char* name) { return reinterpret_cast<T>(dlsym(module, name)); }

extern "C" void* official_init(const char* library, const char* directory, const char* certdir,
                               void (*message)(const char*), void (*connected)(int)) {
    module = dlopen(library, RTLD_NOW | RTLD_GLOBAL);
    if (!module) return nullptr;
    auto create = api<void*(*)(std::string)>("bambu_network_create_agent");
    auto config = api<int(*)(void*, std::string)>("bambu_network_set_config_dir");
    auto cert = api<int(*)(void*, std::string, std::string)>("bambu_network_set_cert_file");
    auto queue = api<int(*)(void*, std::function<void(std::function<void()>)>)>("bambu_network_set_queue_on_main_fn");
    auto on_message = api<int(*)(void*, std::function<void(std::string,std::string)>)>("bambu_network_set_on_local_message_fn");
    auto on_network = api<int(*)(void*, std::function<void(std::string,std::string)>)>("bambu_network_set_on_message_fn");
    auto on_connected = api<int(*)(void*, std::function<void(int,std::string,std::string)>)>("bambu_network_set_on_local_connect_fn");
    auto start = api<int(*)(void*)>("bambu_network_start");
    if (!create || !config || !cert || !queue || !on_message || !on_connected || !start) return nullptr;
    auto agent = create(directory);
    if (!agent || config(agent, directory) || cert(agent, certdir, "slicer_base64.cer")) return nullptr;
    auto headers = api<int(*)(void*,std::map<std::string,std::string>)>("bambu_network_set_extra_http_header");
    if (headers) headers(agent, {{"X-BBL-Client-Type","slicer"},{"X-BBL-Client-Name","BambuStudio"},
        {"X-BBL-Client-Version","02.08.02.61"},{"X-BBL-OS-Type","linux"},{"X-BBL-Language","en"}});
    queue(agent, [](std::function<void()> action) { action(); });
    on_message(agent, [message](std::string, std::string text) { message(text.c_str()); });
    if (on_network) on_network(agent, [message](std::string, std::string text) { message(text.c_str()); });
    on_connected(agent, [connected](int status, std::string, std::string) { connected(status); });
    if (start(agent)) return nullptr;
    return agent;
}
extern "C" int official_prepare_cert(void* agent, const char* serial) {
    // NetworkAgent::check_cert() resolves this export; its C++ method name is not the ABI name.
    auto check = api<int(*)(void*)>("bambu_network_update_cert");
    auto install = api<void(*)(void*,std::string,bool)>("bambu_network_install_device_cert");
    if (!check || !install) return -999;
    int rc = check(agent);
    if (rc == 0) install(agent, serial, true);
    return rc;
}
extern "C" int official_connect(void* agent, const char* serial, const char* ip, const char* password) {
    auto fn = api<int(*)(void*,std::string,std::string,std::string,std::string,bool)>("bambu_network_connect_printer");
    return fn ? fn(agent, serial, ip, "bblp", password, true) : -999;
}
extern "C" int official_send(void* agent, const char* serial, const char* json) {
    auto fn = api<int(*)(void*,std::string,std::string,int,int)>("bambu_network_send_message_to_printer");
    return fn ? fn(agent, serial, json, 1, 0) : -999;
}
extern "C" int official_start_file(void* agent, const char* serial, const char* ip, const char* password,
        const char* local, const char* remote, const char* digest, const char* name,
        void (*progress)(int,int,const char*)) {
    auto start = api<int(*)(void*,BBL::PrintParams,BBL::OnUpdateStatusFn,BBL::WasCancelledFn)>("bambu_network_start_sdcard_print");
    if (!start) return -999;
    BBL::PrintParams p{};
    p.dev_id = serial; p.task_name = name; p.project_name = name;
    p.filename = local; p.config_filename = local; p.plate_index = 1;
    p.ftp_file = remote; p.ftp_file_md5 = digest;
    p.connection_type = "lan"; p.print_type = "from_sdcard_view"; p.dst_file = remote;
    p.dev_ip = ip; p.username = "bblp"; p.password = password;
    p.use_ssl_for_ftp = true; p.use_ssl_for_mqtt = true;
    p.task_bed_leveling = true; p.task_flow_cali = true; p.task_vibration_cali = false;
    p.task_layer_inspect = true; p.task_use_ams = true; p.task_bed_type = "textured_plate";
    p.try_emmc_print = true;
    p.ams_mapping = "[1]";
    p.ams_mapping2 = "[{\"ams_id\":0,\"slot_id\":1}]";
    return start(agent, p, [progress](int s,int c,std::string text){progress(s,c,text.c_str());}, [](){return false;});
}
