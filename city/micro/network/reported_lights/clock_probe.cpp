// SOFTWARE TEST: measure the signal clock with no vehicles.
#include <libsumo/libsumo.h>
#include <fstream>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

using namespace libsumo;

int main(int argc, char** argv) {
    if (argc != 4) return 2;
    const std::string target = argv[3];
    std::vector<std::pair<double, int>> changes;
    try {
        Simulation::start({"sumo", "-n", argv[2], "--begin", "0", "--end", "400", "--seed", "42",
                           "--threads", "1", "--no-step-log", "true", "--time-to-teleport", "300"});
        int phase = TrafficLight::getPhase(target);
        changes.push_back({Simulation::getTime(), phase});
        while (Simulation::getTime() < 400) {
            Simulation::step();
            const int next = TrafficLight::getPhase(target);
            if (next != phase) {
                phase = next;
                changes.push_back({Simulation::getTime(), phase});
            }
        }
        Simulation::close();
        std::ofstream out(argv[1]);
        out << '[';
        bool comma = false;
        for (const auto& p : changes) {
            if (comma) out << ',';
            comma = true;
            out << '[' << p.first << ',' << p.second << ']';
        }
        out << "]\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        if (Simulation::isLoaded()) Simulation::close();
        return 1;
    }
}
