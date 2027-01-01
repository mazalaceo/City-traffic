// SOFTWARE TEST. Read local queues inside SUMO, without a socket.
#include <libsumo/libsumo.h>
#include <algorithm>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <vector>

using namespace libsumo;

void strings(std::ostream& out, const std::set<std::string>& values) {
    out << '[';
    bool comma = false;
    for (const auto& v : values) {
        if (comma) out << ',';
        comma = true;
        out << std::quoted(v);
    }
    out << ']';
}

int main(int argc, char** argv) {
    if (argc < 5) return 2;
    const std::string folder = argv[1];
    const double stop = std::stod(argv[2]);
    std::map<std::string, std::string> lanes;
    std::set<std::string> incoming, outgoing;
    std::set<std::pair<std::string, std::string>> main;
    std::ifstream inputs(folder + "/lanes.txt");
    std::string kind, id, edge;
    while (inputs >> kind >> id >> edge) {
        if (kind == "main") main.insert({id, edge});
        else {
            lanes[id] = kind;
            if (kind == "incoming") incoming.insert(edge);
            if (kind == "outgoing") outgoing.insert(edge);
        }
    }
    std::vector<std::string> command;
    for (int i = 3; i < argc; ++i) command.push_back(argv[i]);
    std::map<std::string, std::set<std::string>> standing;
    std::map<std::string, double> maximum_wait;
    std::set<std::string> local_standing, nearby_standing, internal_standing, collisions, passed;
    std::map<std::string, std::pair<std::string, std::string>> pending;
    std::map<std::string, int> entry_index;
    std::map<std::string, int> service;
    try {
        Simulation::start(command);
        std::cout << "SOFTWARE TEST " << Simulation::getVersion().second << '\n';
        while (Simulation::getTime() < stop) {
            Simulation::step();
            for (const auto& car : Simulation::getStartingTeleportIDList()) pending.erase(car);
            for (const auto& car : Simulation::getCollidingVehiclesIDList()) collisions.insert(car);
            for (const auto& entry : lanes) {
                const auto& lane = entry.first;
                const auto& category = entry.second;
                for (const auto& car : Lane::getLastStepVehicleIDs(lane)) {
                    const double wait = Vehicle::getWaitingTime(car);
                    maximum_wait[lane] = std::max(maximum_wait[lane], wait);
                    if (wait >= 300) {
                        standing[lane].insert(car);
                        nearby_standing.insert(car);
                        if (category == "incoming" || category == "internal") local_standing.insert(car);
                        if (category == "internal") internal_standing.insert(car);
                    }
                    if (category == "incoming" && !pending.count(car)) {
                        const auto route = Vehicle::getRoute(car);
                        const int pos = Vehicle::getRouteIndex(car);
                        if (pos + 1 < (int)route.size() && main.count({route[pos], route[pos + 1]})) {
                            pending[car] = {route[pos], route[pos + 1]};
                            entry_index[car] = pos;
                        }
                    }
                }
            }
            const auto arrived_list = Simulation::getArrivedIDList();
            const std::set<std::string> arrived(arrived_list.begin(), arrived_list.end());
            for (auto it = pending.begin(); it != pending.end();) {
                const auto& car = it->first;
                // A one-step sample may skip the short outgoing road entirely.
                const bool completed = arrived.count(car) ||
                    (Vehicle::getRouteIndex(car) > entry_index.at(car) && Vehicle::getRoadID(car)[0] != ':');
                if (completed) {
                    ++service[it->second.first];
                    passed.insert(car);
                    entry_index.erase(car);
                    it = pending.erase(it);
                } else ++it;
            }
        }
        Simulation::close();
        std::ofstream out(folder + "/probe.json.part");
        out << "{\"status\":\"VERIFIED SOFTWARE TEST\",\"standing_local\":";
        strings(out, local_standing);
        out << ",\"standing_nearby\":"; strings(out, nearby_standing);
        out << ",\"standing_internal\":"; strings(out, internal_standing);
        out << ",\"collision_cars\":"; strings(out, collisions);
        out << ",\"main_service\":{";
        bool comma = false;
        for (const auto& item : service) {
            if (comma) out << ',';
            comma = true;
            out << std::quoted(item.first) << ':' << item.second;
        }
        out << "},\"standing_by_lane\":{";
        comma = false;
        for (const auto& item : standing) {
            if (comma) out << ',';
            comma = true;
            out << std::quoted(item.first) << ':'; strings(out, item.second);
        }
        out << "},\"max_wait_by_lane\":{";
        comma = false;
        for (const auto& item : maximum_wait) {
            if (comma) out << ',';
            comma = true;
            out << std::quoted(item.first) << ':' << item.second;
        }
        out << "}}\n";
        out.close();
        std::rename((folder + "/probe.json.part").c_str(), (folder + "/probe.json").c_str());
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        if (Simulation::isLoaded()) Simulation::close();
        return 1;
    }
}
