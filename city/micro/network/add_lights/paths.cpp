// Exact lane-to-lane supplement to the existing isolated-path check. SOFTWARE TEST.
#include <libsumo/libsumo.h>
#include <algorithm>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
using namespace libsumo;

int main(int argc,char** argv) {
    if (argc!=5) return 2;
    try {
        const std::string folder=argv[3];
        Simulation::start({"sumo","-n",argv[1],"--seed",argv[4],"--threads","1",
            "--step-length","0.1","--time-to-teleport","-1","--no-step-log","true",
            "--collision.check-junctions","true","--collision.action","warn",
            "--log",folder+"/sumo.log","--tripinfo-output",folder+"/tripinfo.xml",
            "--tripinfo-output.write-unfinished","true","--tripinfo-output.write-undeparted","true"});
        std::ifstream input(argv[2]);
        std::ofstream output(folder+"/paths.csv");
        output<<"id,finished,seconds,lifts,collisions,longest_stop_s,expected_via,chosen_via,chosen_to\n";
        std::string line;
        while (std::getline(input,line)) {
            std::istringstream row(line);
            std::string id,from_lane,to_lane,via,from,to;
            if (!(row>>id>>from_lane>>to_lane>>via>>from>>to)) throw std::runtime_error("Bad path row");
            Route::add(id,{from,to});
            Vehicle::add(id,id,"DEFAULT_VEHTYPE","now",from_lane,"0","0",to_lane,"0.1");
            Vehicle::setLaneChangeMode(id,0);
            const double start=Simulation::getTime();
            bool finished=false;
            int lifts=0,collisions=0;
            double stop=0,longest=0;
            std::string chosen_via,chosen_to;
            while (Simulation::getTime()-start<600) {
                Simulation::step();
                lifts+=Simulation::getStartingTeleportNumber();
                collisions+=Simulation::getCollidingVehiclesNumber();
                const auto active=Vehicle::getIDList();
                const auto arrived=Simulation::getArrivedIDList();
                if (std::find(active.begin(),active.end(),id)!=active.end()) {
                    stop=Vehicle::getSpeed(id)<0.1 ? stop+0.1 : 0;
                    longest=std::max(longest,stop);
                    if (Vehicle::getRoadID(id)==from) {
                        const auto next=Vehicle::getNextLinks(id);
                        if (!next.empty()) {
                            chosen_via=next.front().approachedInternal;
                            chosen_to=next.front().approachedLane;
                        }
                    }
                }
                if (std::find(arrived.begin(),arrived.end(),id)!=arrived.end()) {finished=true;break;}
            }
            output<<id<<','<<finished<<','<<Simulation::getTime()-start<<','<<lifts<<','<<collisions
                  <<','<<longest<<','<<via<<','<<chosen_via<<','<<chosen_to<<'\n';
            if (!finished) {
                const auto active=Vehicle::getIDList();
                if (std::find(active.begin(),active.end(),id)!=active.end()) Vehicle::remove(id);
                else throw std::runtime_error("Unentered isolated path");
            }
        }
        Simulation::close();
    } catch (const std::exception& e) {
        std::cerr<<e.what()<<'\n';
        if (Simulation::isLoaded()) Simulation::close();
        return 1;
    }
    return 0;
}
