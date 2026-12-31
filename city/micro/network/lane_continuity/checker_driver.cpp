#include <libsumo/Simulation.h>
#include <libsumo/Vehicle.h>
#include <libsumo/Lane.h>
#include <libsumo/TrafficLight.h>
#include <iomanip>

using namespace libsumo;
using namespace std;

// Forward each call to the installed simulator in this process.
extern "C" const char* call(int argc, const char** argv) {
    static string result;
    vector<string> a(argv, argv + argc);
    auto op = a.at(0);
    ostringstream out;
    out << setprecision(17);
    try {
        if (op == "start") Simulation::start(vector<string>(a.begin()+1, a.end()));
        else if (op == "step") Simulation::step();
        else if (op == "close") Simulation::close();
        else if (op == "ids") {
            for (auto id : Vehicle::getIDList()) out << id << " ";
        }
        else if (op == "speed") Vehicle::setSpeed(a.at(1), stod(a.at(2)));
        else if (op == "mode") Vehicle::setSpeedMode(a.at(1), stoi(a.at(2)));
        else if (op == "laneMode") Vehicle::setLaneChangeMode(a.at(1), stoi(a.at(2)));
        else if (op == "lane") Vehicle::changeLane(a.at(1), stoi(a.at(2)), stod(a.at(3)));
        else if (op == "position") {
            auto p = Vehicle::getPosition(a.at(1));
            out << p.x << " " << p.y;
        }
        else if (op == "road") out << Vehicle::getRoadID(a.at(1));
        else if (op == "distance") out << Vehicle::getLanePosition(a.at(1));
        else if (op == "move") Vehicle::moveTo(a.at(1), a.at(2), stod(a.at(3)));
        else if (op == "limit") Lane::setMaxSpeed(a.at(1), stod(a.at(2)));
        else if (op == "lights") {
            for (auto logic : TrafficLight::getAllProgramLogics(a.at(1))) {
                for (auto phase : logic.phases)
                    out << phase->duration << " " << phase->minDur << " " << phase->maxDur << " ";
                out << "\n";
            }
        } else if (op == "setLights") {
            auto logic = TrafficLight::getAllProgramLogics(a.at(1)).at(stoi(a.at(2)));
            int i = 3;
            for (auto phase : logic.phases) {
                phase->duration = stod(a.at(i++));
                phase->minDur = stod(a.at(i++));
                phase->maxDur = stod(a.at(i++));
            }
            TrafficLight::setProgramLogic(a.at(1), logic);
        } else throw runtime_error("Unsupported call");
        result = out.str();
    } catch (const exception& e) {
        result = string("ERROR ") + e.what();
    }
    return result.c_str();
}
