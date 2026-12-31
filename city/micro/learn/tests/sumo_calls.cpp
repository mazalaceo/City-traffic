// Test-only access to the installed simulator on hosts without local sockets.
// The tiny maps use single-word IDs. Keep double precision across the text interface.
#include <libsumo/Simulation.h>
#include <libsumo/Vehicle.h>
#include <libsumo/Edge.h>
#include <iomanip>
#include <sstream>

using namespace libsumo;
using namespace std;

extern "C" const char* call_sumo(const char* method, int count, const char** args) {
    static string result;
    string name(method);
    vector<string> a(args, args + count);
    ostringstream out;
    out << setprecision(17);
    try {
        if (name == "start") Simulation::start(a);
        else if (name == "step") Simulation::step(stod(a.at(0)));
        else if (name == "close") Simulation::close();
        else if (name == "subscribe") Edge::subscribe(a.at(0), {stoi(a.at(1)), stoi(a.at(2))});
        else if (name == "results") {
            for (auto& [edge, values] : Edge::getAllSubscriptionResults()) {
                for (auto& [code, value] : values) {
                    out << edge << " " << code << " ";
                    if (code == LAST_STEP_MEAN_SPEED) out << dynamic_cast<TraCIDouble&>(*value).value;
                    else out << dynamic_cast<TraCIInt&>(*value).value;
                    out << "\n";
                }
            }
        } else if (name == "ids") {
            for (auto& id : Vehicle::getIDList()) out << id << " ";
        } else if (name == "road") out << Vehicle::getRoadID(a.at(0));
        else if (name == "index") out << Vehicle::getRouteIndex(a.at(0));
        else if (name == "position") out << Vehicle::getLanePosition(a.at(0));
        else if (name == "route") {
            for (auto& id : Vehicle::getRoute(a.at(0))) out << id << " ";
        } else if (name == "set") Vehicle::setRoute(a.at(0), vector<string>(a.begin() + 1, a.end()));
        else throw invalid_argument(name);
        result = out.str();
    } catch (const exception& error) {
        result = "ERROR " + string(error.what());
    }
    return result.c_str();
}
