// Observe cars without changing their routes or driving settings.
#include <libsumo/libsumo.h>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <string>
using namespace libsumo;
struct Stand { double start, last; std::string first, road; };
int main(int argc, char** argv) {
    if (argc < 4) return 2;
    std::ofstream out(argv[1]);
    out.precision(17);
    std::ofstream proof(std::string(argv[1]) + ".waiting.tsv");
    proof.precision(17);
    std::vector<std::string> command;
    for (int i = 2; i < argc; ++i) command.push_back(argv[i]);
    std::map<std::string, Stand> active;
    auto finish = [&](const std::string& id, double t, const std::string& why) {
        auto it = active.find(id);
        if (it == active.end()) return;
        const auto& s = it->second;
        if (s.last - s.start >= 300) {
            out << id << '\t' << s.start << '\t' << s.last << '\t' << s.first << '\t'
                << s.road << '\t' << t << '\t' << why << '\n';
            out.flush();
        }
        active.erase(it);
    };
    try {
        Simulation::start(command);
        const double step = Simulation::getDeltaT();
        if (step != 1) throw std::runtime_error("one-second steps required");
        while (Simulation::getTime() < Simulation::getEndTime()) {
            Simulation::step();
            const double t = Simulation::getTime() - step;
            for (const auto& id : Simulation::getStartingTeleportIDList()) finish(id, t, "lifted");
            std::set<std::string> present;
            for (const auto& id : Vehicle::getIDList()) {
                // Teleporting cars have no lane and are outside the road system.
                const auto lane = Vehicle::getLaneID(id);
                if (lane.empty()) continue;
                present.insert(id);
                if (Vehicle::getSpeed(id) < 0.1) {
                    const auto road = Vehicle::getRoadID(id);
                    auto it = active.find(id);
                    if (it == active.end()) active[id] = {t, t, road, road};
                    else { it->second.last = t; it->second.road = road; }
                    const auto& s = active.at(id);
                    if (t - s.start == 300) proof << id << '\t' << t << '\t'
                        << s.start << '\t' << s.first << '\t' << road << '\t'
                        << Vehicle::getWaitingTime(id) << '\n';
                } else finish(id, t, "drove on");
            }
            std::vector<std::string> gone;
            for (const auto& [id, s] : active) if (!present.count(id)) gone.push_back(id);
            const auto arrivals = Simulation::getArrivedIDList();
            const std::set<std::string> arrived(arrivals.begin(), arrivals.end());
            for (const auto& id : gone) finish(id, t, arrived.count(id) ? "drove on" : "removed");
        }
        while (!active.empty()) finish(active.begin()->first, Simulation::getTime(), "end of window");
        Simulation::close();
        if (!out) throw std::runtime_error("cannot write stands");
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        if (Simulation::isLoaded()) Simulation::close();
        return 1;
    }
}
