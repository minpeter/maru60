// Minimal C ABI adapter for the std::string API in Bambu Studio's NetworkAgent.hpp.
// Only construct/configure the agent required by the FileTransfer module.
// No print, motion, heater, MQTT, cloud-login or discovery functions are exposed.
#include <dlfcn.h>
#include <string>

extern "C" void* init_network(const char* filename, const char* directory) {
    auto module = dlopen(filename, RTLD_NOW | RTLD_GLOBAL);
    if (!module) return nullptr;
    auto create = reinterpret_cast<void*(*)(std::string)>(dlsym(module, "bambu_network_create_agent"));
    auto configure = reinterpret_cast<int(*)(void*, std::string)>(dlsym(module, "bambu_network_set_config_dir"));
    if (!create || !configure) return nullptr;
    auto agent = create(std::string(directory));
    if (!agent || configure(agent, std::string(directory)) != 0) return nullptr;
    return agent;
}
