// Local vehicle queries through the installed SUMO library. No socket is used.
#include <libsumo/libsumo.h>
#include <zlib.h>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>

using namespace libsumo;

struct Window { std::string place; double start, stop; };

void strings(std::ostream& out, const std::vector<std::string>& values) {
    out << '[';
    bool comma = false;
    for (const auto& value : values) {
        if (comma) out << ',';
        comma = true;
        out << std::quoted(value);
    }
    out << ']';
}

void details(std::ostream& out, const std::string& id) {
    const auto leader = Vehicle::getLeader(id, 100);
    out << ",\"leader\":[" << std::quoted(leader.first) << ',' << leader.second << "],\"foes\":[";
    bool comma = false;
    for (const auto& f : Vehicle::getJunctionFoes(id, 60)) {
        if (comma) out << ',';
        comma = true;
        out << '[' << std::quoted(f.foeId) << ',' << f.egoDist << ',' << f.foeDist << ','
            << f.egoExitDist << ',' << f.foeExitDist << ',' << std::quoted(f.egoLane) << ','
            << std::quoted(f.foeLane) << ',' << f.egoResponse << ',' << f.foeResponse << ']';
    }
    out << "],\"tls\":[";
    comma = false;
    for (const auto& light : Vehicle::getNextTLS(id)) {
        if (comma) out << ',';
        comma = true;
        out << '[' << std::quoted(light.id) << ',' << light.tlIndex << ',' << light.dist << ','
            << std::quoted(std::string(1, light.state)) << ']';
    }
    out << "],\"best_lanes\":[";
    comma = false;
    for (const auto& lane : Vehicle::getBestLanes(id)) {
        if (comma) out << ',';
        comma = true;
        out << '[' << std::quoted(lane.laneID) << ',' << lane.length << ',' << lane.occupation << ','
            << lane.bestLaneOffset << ',' << lane.allowsContinuation << ',';
        strings(out, lane.continuationLanes);
        out << ']';
    }
    out << ']';
}

int main(int argc, char** argv) {
    if (argc < 4) return 2;
    const std::string folder = argv[1];
    std::vector<std::string> command;
    for (int i = 2; i < argc; ++i) command.push_back(argv[i]);
    std::vector<Window> windows;
    std::ifstream winfile(folder + "/windows.txt");
    Window window;
    double stop = 0, start = 1e20;
    while (winfile >> window.place >> window.start >> window.stop) {
        windows.push_back(window);
        stop = std::max(stop, window.stop);
        start = std::min(start, window.start);
    }
    std::map<std::string, std::set<std::string>> lanes, lights;
    std::ifstream lanefile(folder + "/lanes.txt");
    std::string kind, place, id;
    while (lanefile >> kind >> place >> id) (kind == "lane" ? lanes : lights)[place].insert(id);
    gzFile trace = gzopen((folder + "/trace.jsonl.gz").c_str(), "wb");
    if (windows.empty() || !trace) return 2;
    std::set<std::string> seen;
    try {
        Simulation::start(command);
        std::cout << "SOFTWARE TEST " << Simulation::getVersion().second << '\n';
        if (start > 0) Simulation::step(start);
        while (Simulation::getTime() < stop) {
            Simulation::step();
            const double t = Simulation::getTime();
            std::set<std::string> active, local_lanes, local_lights, cars;
            for (const auto& w : windows) if (w.start <= t && t <= w.stop) active.insert(w.place);
            if (active.empty()) continue;
            for (const auto& p : active) {
                local_lanes.insert(lanes[p].begin(), lanes[p].end());
                local_lights.insert(lights[p].begin(), lights[p].end());
            }
            for (const auto& lane : local_lanes) {
                const auto vehicles = Lane::getLastStepVehicleIDs(lane);
                cars.insert(vehicles.begin(), vehicles.end());
            }
            for (const auto& car : cars) if (seen.insert(car).second) {
                std::ostringstream row;
                row << std::boolalpha << std::setprecision(12) << "{\"kind\":\"route\",\"vehicle\":"
                    << std::quoted(car) << ",\"edges\":";
                strings(row, Vehicle::getRoute(car));
                row << ",\"length\":" << Vehicle::getLength(car) << ",\"min_gap\":" << Vehicle::getMinGap(car) << "}\n";
                const auto s = row.str(); gzwrite(trace, s.data(), s.size());
            }
            std::ostringstream row;
            row << std::boolalpha << std::setprecision(12) << "{\"time\":" << t << ",\"places\":";
            strings(row, std::vector<std::string>(active.begin(), active.end()));
            row << ",\"cars\":{";
            bool comma = false;
            std::set<std::string> detailed_lanes;
            for (const auto& car : cars) {
                if (comma) row << ',';
                comma = true;
                const auto lane = Vehicle::getLaneID(car);
                const double wait = Vehicle::getWaitingTime(car);
                row << std::quoted(car) << ":{\"lane\":" << std::quoted(lane) << ",\"pos\":"
                    << Vehicle::getLanePosition(car) << ",\"speed\":" << Vehicle::getSpeed(car)
                    << ",\"wait\":" << wait << ",\"route_index\":" << Vehicle::getRouteIndex(car);
                if (wait >= 20 && ((int)t % 5 == 0 || wait == 20)) {
                    details(row, car);
                    detailed_lanes.insert(lane);
                }
                row << '}';
            }
            row << "},\"links\":{";
            comma = false;
            for (const auto& lane : detailed_lanes) {
                if (comma) row << ',';
                comma = true;
                row << std::quoted(lane) << ":[";
                bool next = false;
                for (const auto& link : Lane::getLinks(lane)) {
                    if (next) row << ',';
                    next = true;
                    row << '[' << std::quoted(link.approachedLane) << ',' << link.hasPrio << ',' << link.isOpen
                        << ',' << link.hasFoe << ',' << std::quoted(link.approachedInternal) << ','
                        << std::quoted(link.state) << ',' << std::quoted(link.direction) << ',' << link.length << ']';
                }
                row << ']';
            }
            row << "},\"lights\":{";
            comma = false;
            for (const auto& light : local_lights) {
                if (comma) row << ',';
                comma = true;
                row << std::quoted(light) << ':' << std::quoted(TrafficLight::getRedYellowGreenState(light));
            }
            row << "}}\n";
            const auto s = row.str(); gzwrite(trace, s.data(), s.size());
        }
        Simulation::close();
        gzclose(trace);
    } catch (const std::exception& error) {
        gzclose(trace);
        std::cerr << error.what() << '\n';
        if (Simulation::isLoaded()) Simulation::close();
        return 1;
    }
    return 0;
}
