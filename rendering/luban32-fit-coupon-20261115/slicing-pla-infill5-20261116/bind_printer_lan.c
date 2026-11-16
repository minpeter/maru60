// Bind only this process's connections to the owner's printer to its LAN NIC.
// Does not alter routing, TLS, authentication, or any network payload.
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dlfcn.h>
#include <sys/socket.h>

int connect(int fd, const struct sockaddr* address, socklen_t length) {
    static int (*real_connect)(int,const struct sockaddr*,socklen_t);
    if (!real_connect) real_connect = dlsym(RTLD_NEXT, "connect");
    if (address->sa_family == AF_INET && length >= sizeof(struct sockaddr_in)) {
        const struct sockaddr_in* ipv4 = (const struct sockaddr_in*)address;
        if (ipv4->sin_addr.s_addr == inet_addr("192.168.0.13")) {
            if (setsockopt(fd, SOL_SOCKET, SO_BINDTODEVICE, "ens18", sizeof("ens18"))) return -1;
        }
    }
    return real_connect(fd, address, length);
}
