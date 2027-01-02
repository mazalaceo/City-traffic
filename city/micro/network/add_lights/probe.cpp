// SOFTWARE TEST recorder. One SUMO process, no socket.
#include <libsumo/libsumo.h>
#include <zlib.h>
#include <algorithm>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>
using namespace libsumo;

void strings(std::ostream& out, const std::set<std::string>& values) {
    out << '[';
    bool comma = false;
    for (const auto& value : values) {
        if (comma) out << ',';
        comma = true;
        out << std::quoted(value);
    }
    out << ']';
}

int main(int argc, char** argv) {
    if (argc < 5) return 2;
    const std::string folder = argv[1];
    const double end = std::stod(argv[2]);
    std::vector<std::string> command;
    for (int i = 3; i < argc; ++i) command.push_back(argv[i]);
    std::map<std::string, std::vector<std::string>> approaches;
    std::set<std::string> monitored, target_in;
    std::ifstream in(folder + "/lanes.txt");
    std::string category, lane, edge;
    while (in >> category >> lane >> edge) {
        monitored.insert(lane);
        if (category == "in") {
            approaches[edge].push_back(lane);
            target_in.insert(edge);
        }
    }
    const bool city = std::ifstream(folder + "/city").good();
    gzFile trace = gzopen((folder + "/positions.gz").c_str(), "wb1");
    if (!trace) return 3;
    std::map<std::string, int> stop, longest, queue_max, service, queued, pending_index;
    std::map<std::string, long long> queue_sum;
    std::map<std::string, std::set<std::string>> standing;
    std::map<std::string, std::pair<std::string,std::string>> pending;
    std::set<std::string> collisions, lifts;
    std::map<std::string,std::string> last_lane, lift_lanes;
    int samples = 0;
    try {
        Simulation::start(command);
        const double lift_threshold = std::stod(Simulation::getOption("time-to-teleport"));
        std::ofstream clocks(folder + "/clock.csv");
        clocks << "time,controller,phase,state\n";
        const auto controllers = TrafficLight::getIDList();
        std::map<std::string,int> last_phase;
        while (Simulation::getTime() < end) {
            Simulation::step();
            const double t = Simulation::getTime();
            ++samples;
            if (t <= 400) {
                for (const auto& tl : controllers) {
                    const int phase = TrafficLight::getPhase(tl);
                    if (!last_phase.count(tl) || last_phase[tl] != phase) {
                        clocks << t << ',' << tl << ',' << phase << ',' << TrafficLight::getRedYellowGreenState(tl) << '\n';
                        last_phase[tl] = phase;
                    }
                }
            }
            for (const auto& v : Simulation::getStartingTeleportIDList()) {
                lifts.insert(v);
                if (last_lane.count(v)) {
                    lift_lanes[v] = last_lane[v];
                    if (lift_threshold >= 300) {
                        standing[last_lane[v]].insert(v);
                        longest[last_lane[v]] = std::max(longest[last_lane[v]], (int)lift_threshold);
                    }
                }
                stop.erase(v);
                pending.erase(v);
                pending_index.erase(v);
            }
            for (const auto& v : Simulation::getCollidingVehiclesIDList()) collisions.insert(v);
            for (const auto& approach : approaches) {
                int queue = 0;
                for (const auto& l : approach.second) queue += Lane::getLastStepHaltingNumber(l);
                queue_max[approach.first] = std::max(queue_max[approach.first], queue);
                queue_sum[approach.first] += queue;
            }
            std::ostringstream rows;
            rows << std::setprecision(12);
            auto cars = Vehicle::getIDList();
            int recorded = 0;
            std::set<std::string> active(cars.begin(), cars.end());
            // Count the old movement before a new approach replaces it.
            const auto arrived_list = Simulation::getArrivedIDList();
            std::set<std::string> arrived(arrived_list.begin(), arrived_list.end());
            for (auto it = pending.begin(); it != pending.end();) {
                const auto& v = it->first;
                bool finished = arrived.count(v);
                if (active.count(v)) {
                    const auto road = Vehicle::getRoadID(v);
                    finished = Vehicle::getRouteIndex(v) > pending_index[v] && !road.empty() && road[0] != ':';
                }
                if (finished) ++service[it->second.first + ">" + it->second.second];
                if (finished || !active.count(v)) {
                    pending_index.erase(v);
                    it = pending.erase(it);
                } else ++it;
            }
            for (const auto& v : cars) {
                const auto l = Vehicle::getLaneID(v);
                last_lane[v] = l;
                if (city && !monitored.count(l)) continue;
                const double speed = Vehicle::getSpeed(v);
                const auto position = Vehicle::getPosition(v);
                rows << v << ' ' << position.x << ' ' << position.y << ' ' << Vehicle::getAngle(v)
                     << ' ' << speed << ' ' << l << ' ' << Vehicle::getLength(v) << ' ' << Vehicle::getWidth(v) << '\n';
                ++recorded;
                stop[v] = speed < 0.1 ? stop[v] + 1 : 0;
                longest[l] = std::max(longest[l], stop[v]);
                if (stop[v] >= 300) standing[l].insert(v);
                const auto road = Vehicle::getRoadID(v);
                if (target_in.count(road)) {
                    const auto route = Vehicle::getRoute(v);
                    int index = Vehicle::getRouteIndex(v);
                    if (index + 1 < (int)route.size()) {
                        const auto key = std::make_pair(road, route[index+1]);
                        pending[v] = key;
                        pending_index[v] = index;
                        if (speed < 0.1) ++queued[key.first + ">" + key.second];
                    }
                }
            }
            std::ostringstream head;
            head << "T " << t << ' ' << recorded << '\n';
            const auto h = head.str(), r = rows.str();
            if (gzwrite(trace, h.data(), h.size()) <= 0 ||
                (!r.empty() && gzwrite(trace, r.data(), r.size()) <= 0)) throw std::runtime_error("Trace write failed");
            for (auto it = stop.begin(); it != stop.end();) {
                if (!active.count(it->first)) it = stop.erase(it);
                else ++it;
            }
        }
        Simulation::close();
        if (gzclose(trace) != Z_OK) throw std::runtime_error("Trace close failed");
        trace = nullptr;
        std::ofstream out(folder + "/probe.json");
        out << "{\"samples\":" << samples << ",\"collisions\":";
        strings(out, collisions);
        out << ",\"lifts\":"; strings(out, lifts);
        out << ",\"lift_lanes\":{";
        bool lift_comma = false;
        for (const auto& item : lift_lanes) {
            if (lift_comma) out << ',';
            lift_comma = true;
            out << std::quoted(item.first) << ':' << std::quoted(item.second);
        }
        out << "},\"standing_by_lane\":{";
        bool comma = false;
        for (const auto& item : standing) {
            if (comma) out << ',';
            comma = true;
            out << std::quoted(item.first) << ':'; strings(out, item.second);
        }
        out << "},\"queues\":{";
        comma = false;
        for (const auto& a : approaches) {
            if (comma) out << ',';
            comma = true;
            out << std::quoted(a.first) << ":{\"max\":" << queue_max[a.first]
                << ",\"sum\":" << queue_sum[a.first] << '}';
        }
        out << "},\"service\":{";
        comma = false;
        for (const auto& item : service) {
            if (comma) out << ',';
            comma = true;
            out << std::quoted(item.first) << ':' << item.second;
        }
        out << "},\"queued_seconds\":{";
        comma = false;
        for (const auto& item : queued) {
            if (comma) out << ',';
            comma = true;
            out << std::quoted(item.first) << ':' << item.second;
        }
        out << "},\"max_stop_by_lane\":{";
        comma = false;
        for (const auto& item : longest) {
            if (comma) out << ',';
            comma = true;
            out << std::quoted(item.first) << ':' << item.second;
        }
        out << "}}\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        if (trace) gzclose(trace);
        if (Simulation::isLoaded()) Simulation::close();
        return 1;
    }
    return 0;
}
