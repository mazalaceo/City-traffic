// Existing short_links isolated-path check, with separate trip delay output. SOFTWARE TEST.
#include <libsumo/libsumo.h>
#include <algorithm>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
using namespace libsumo;

int main(int argc, char** argv) {
    if (argc != 5) return 2;
    try {
        Simulation::start({"sumo", "-n", argv[1], "--seed", argv[4], "--threads", "1",
                           "--time-to-teleport", "-1", "--no-step-log", "true",
                           "--collision.check-junctions", "true", "--collision.action", "warn",
                           "--log", std::string(argv[3])+"/sumo.log",
                           "--tripinfo-output", std::string(argv[3])+"/tripinfo.xml"});
        std::ifstream input(argv[2]);
        if (!input) throw std::runtime_error("Missing path schedule");
        std::ofstream output(std::string(argv[3])+"/paths.csv");
        output << "id,entered,finished,seconds,lifts,collisions,longest_stop_s,last_lane\n";
        std::string line;
        while (std::getline(input,line)) {
            std::istringstream row(line);
            std::string id,lane,edge;
            row >> id >> lane;
            std::vector<std::string> edges;
            while (row >> edge) edges.push_back(edge);
            if (edges.size()<2) throw std::runtime_error("Short trial path");
            Route::add(id,edges);
            Vehicle::add(id,id,"DEFAULT_VEHTYPE","now",lane,"0","0");
            const double start = Simulation::getTime();
            bool entered=false,finished=false;
            int lifts=0,collisions=0,stopped=0,longest=0;
            std::string last;
            while (Simulation::getTime()-start < 600) {
                Simulation::step();
                const auto active=Vehicle::getIDList();
                const auto arrived=Simulation::getArrivedIDList();
                lifts+=Simulation::getStartingTeleportNumber();
                collisions+=Simulation::getCollidingVehiclesNumber();
                if (std::find(active.begin(),active.end(),id)!=active.end()) {
                    entered=true;
                    last=Vehicle::getLaneID(id);
                    stopped=Vehicle::getSpeed(id)<0.1 ? stopped+1 : 0;
                    longest=std::max(longest,stopped);
                }
                if (std::find(arrived.begin(),arrived.end(),id)!=arrived.end()) {
                    finished=true;
                    break;
                }
            }
            output<<id<<','<<entered<<','<<finished<<','<<Simulation::getTime()-start<<','
                  <<lifts<<','<<collisions<<','<<longest<<','<<last<<'\n';
            if (!finished) {
                const auto active=Vehicle::getIDList();
                if (std::find(active.begin(),active.end(),id)==active.end())
                    throw std::runtime_error("Unentered trial; isolation cannot continue");
                Vehicle::remove(id);
            }
        }
        Simulation::close();
    } catch (const std::exception& error) {
        std::cerr<<error.what()<<'\n';
        if (Simulation::isLoaded()) Simulation::close();
        return 1;
    }
    return 0;
}
