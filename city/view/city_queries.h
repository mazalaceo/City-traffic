// Read-only simulator evidence. Distances are metres, times are seconds.
#include <libsumo/libsumo.h>
#include <iomanip>
#include <set>
#include <algorithm>
#include <sstream>
using namespace libsumo;

inline std::string evidence(const std::string& id) {
    std::ostringstream o;
    o << std::boolalpha << std::setprecision(9);
    const auto lane = Vehicle::getLaneID(id);
    const auto lead = Vehicle::getLeader(id, 100);
    o << "{\"lane\":" << std::quoted(lane) << ",\"pos\":" << Vehicle::getLanePosition(id)
      << ",\"speed\":" << Vehicle::getSpeed(id) << ",\"wait\":" << Vehicle::getWaitingTime(id)
      << ",\"gap\":" << Vehicle::getMinGap(id) << ",\"length\":" << Vehicle::getLength(id)
      << ",\"end_distance\":" << Lane::getLength(lane)-Vehicle::getLanePosition(id)
      << ",\"leader\":[" << std::quoted(lead.first) << ',' << lead.second << ','
      << (lead.first.empty() ? -1 : Vehicle::getSpeed(lead.first)) << "],\"tls\":[";
    bool comma = false;
    for (const auto& light : Vehicle::getNextTLS(id)) {
        if (comma) o << ','; comma = true;
        auto p = Lane::getShape(lane).value.back();
        o << '[' << std::quoted(light.id) << ',' << light.tlIndex << ',' << light.dist << ','
          << std::quoted(std::string(1, light.state)) << ',' << p.x << ',' << p.y << ']';
    }
    o << "],\"foes\":["; comma = false;
    for (const auto& f : Vehicle::getJunctionFoes(id, 30)) {
        if (comma) o << ','; comma = true;
        o << '[' << std::quoted(f.foeId) << ',' << f.egoDist << ',' << f.foeDist << ','
          << f.egoExitDist << ',' << f.foeExitDist << ',' << std::quoted(f.egoLane) << ','
          << std::quoted(f.foeLane) << ',' << f.egoResponse << ',' << f.foeResponse << ']';
    }
    o << "],\"links\":["; comma = false;
    const auto links = Vehicle::getNextLinks(id);
    // Only the first route connection can constrain the current approach.
    if (!links.empty()) {
        const auto& l = links.front();
        o << '[' << std::quoted(l.approachedLane) << ',' << l.hasPrio << ',' << l.isOpen << ','
          << l.hasFoe << ',' << std::quoted(l.approachedInternal) << ',' << std::quoted(l.state) << ']';
    }
    o << "],\"downstream\":["; comma = false;
    if (!links.empty()) for (const auto& car : Lane::getLastStepVehicleIDs(links.front().approachedLane)) {
        if (comma) o << ','; comma = true;
        o << '[' << std::quoted(car) << ',' << Vehicle::getLanePosition(car)-Vehicle::getLength(car)
          << ',' << Vehicle::getSpeed(car) << ']';
    }
    o << "],\"best\":["; comma = false;
    for (const auto& l : Vehicle::getBestLanes(id)) if (l.laneID == lane) {
        o << '[' << std::quoted(l.laneID) << ',' << l.bestLaneOffset << ',' << l.allowsContinuation << ']';
    }
    const auto left = Vehicle::getLaneChangeState(id, 1);
    const auto right = Vehicle::getLaneChangeState(id, -1);
    o << "],\"change\":[" << left.second << ',' << right.second << "],\"stop_state\":" << Vehicle::getStopState(id) << ",\"age\":" << Simulation::getTime()-Vehicle::getDeparture(id);
    const auto route=Vehicle::getRoute(id);const int index=Vehicle::getRouteIndex(id);
    o << ",\"next_road\":[";
    if(index+1<(int)route.size()) {
        bool next=false;const auto edge=route[index+1];
        for(int i=0;i<Edge::getLaneNumber(edge);i++) {
            const auto target=edge+"_"+std::to_string(i);
            auto allowed=Lane::getAllowed(target);
            if(!allowed.empty() && std::find(allowed.begin(),allowed.end(),"passenger")==allowed.end())continue;
            double free=Lane::getLength(target);std::string tail;double speed=-1;
            for(const auto& car:Lane::getLastStepVehicleIDs(target)) {
                const double rear=Vehicle::getLanePosition(car)-Vehicle::getLength(car);
                if(rear<free){free=rear;tail=car;speed=Vehicle::getSpeed(car);}
            }
            if(next)o<<',';next=true;
            o<<'['<<std::quoted(target)<<','<<free<<','<<std::quoted(tail)<<','<<speed<<']';
        }
    }
    o << "],\"beside\":[";bool beside=false;
    for(int mode=0;mode<8;mode++)for(const auto& car:Vehicle::getNeighbors(id,mode)) {
        if(beside)o<<',';beside=true;o<<'['<<std::quoted(car.first)<<','<<car.second<<','<<Vehicle::getSpeed(car.first)<<']';
    }
    o << "],\"walkers\":" << Edge::getLastStepPersonIDs(Vehicle::getRoadID(id)).size()<<'}';
    return o.str();
}
