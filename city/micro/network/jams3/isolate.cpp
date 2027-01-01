// One car at a time on the unchanged map, through each represented local path.
#include <libsumo/libsumo.h>
#include <zlib.h>
#include <algorithm>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>

using namespace libsumo;

int main(int argc, char** argv) {
    if (argc != 5) return 2;
    try {
        Simulation::start({"sumo", "-n", argv[1], "--begin", "0", "--seed", argv[4],
                           "--threads", "1", "--time-to-teleport", "300", "--no-step-log", "true",
                           "--log", std::string(argv[3]) + "/sumo.log"});
        std::ifstream input(argv[2]);
        std::ofstream output(std::string(argv[3]) + "/paths.csv");
        gzFile trace = gzopen((std::string(argv[3])+"/trace.jsonl.gz").c_str(), "wb");
        if (!trace) return 2;
        output << "place,id,start_lane,start,seconds,entered,finished,lifts,collisions,last_lane,last_pos\n";
        std::string line;
        while (std::getline(input, line)) {
            std::istringstream row(line);
            std::string place, id, lane, edge;
            row >> place >> id >> lane;
            std::vector<std::string> edges;
            while (row >> edge) edges.push_back(edge);
            if (edges.size() < 2) return 2;
            Route::add(id, edges);
            Vehicle::add(id, id, "DEFAULT_VEHTYPE", "now", lane, "0", "0");
            const double start = Simulation::getTime();
            bool entered = false, finished = false;
            int lifts = 0, collisions = 0;
            std::string last_lane;
            double last_pos = 0;
            while (Simulation::getTime() - start < 120) {
                Simulation::step();
                const auto active = Vehicle::getIDList();
                const auto arrived = Simulation::getArrivedIDList();
                lifts += Simulation::getStartingTeleportNumber();
                collisions += Simulation::getCollidingVehiclesNumber();
                if (std::find(active.begin(), active.end(), id) != active.end()) {
                    entered = true;
                    last_lane = Vehicle::getLaneID(id);
                    last_pos = Vehicle::getLanePosition(id);
                    std::ostringstream snapshot;
                    snapshot << std::setprecision(12) << "{\"vehicle\":" << std::quoted(id)
                             << ",\"time\":" << Simulation::getTime() << ",\"lane\":" << std::quoted(last_lane)
                             << ",\"pos\":" << last_pos << ",\"speed\":" << Vehicle::getSpeed(id)
                             << ",\"wait\":" << Vehicle::getWaitingTime(id) << ",\"route_index\":" << Vehicle::getRouteIndex(id) << "}\n";
                    const auto text = snapshot.str(); gzwrite(trace, text.data(), text.size());
                }
                if (std::find(arrived.begin(), arrived.end(), id) != arrived.end()) {
                    finished = true;
                    break;
                }
            }
            output << place << ',' << id << ',' << lane << ',' << start << ',' << Simulation::getTime()-start
                   << ',' << entered << ',' << finished << ',' << lifts << ',' << collisions << ','
                   << last_lane << ',' << last_pos << '\n';
            if (!finished) {
                const auto active = Vehicle::getIDList();
                if (std::find(active.begin(), active.end(), id) != active.end()) Vehicle::remove(id);
                else throw std::runtime_error("Unentered car: cannot guarantee an isolated next trial");
            }
        }
        gzclose(trace);
        Simulation::close();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        if (Simulation::isLoaded()) Simulation::close();
        return 1;
    }
    return 0;
}
