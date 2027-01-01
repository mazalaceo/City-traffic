// One unchanged full morning. Each five-minute piece is closed immediately.
#include "city_queries.h"
#include <zlib.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <vector>

void line(gzFile f, const std::string& s) {
    if (gzwrite(f, s.data(), s.size()) != (int)s.size()) throw std::runtime_error("write failed");
}
void number(std::string& s, int64_t n, int bytes) {
    for (int i=0; i<bytes; ++i) s.push_back((n >> (8*i)) & 255);
}
struct Point { double x, y; std::string lane; int epoch; };

int main(int argc, char** argv) {
    if (argc < 4) return 2;
    const std::string folder=argv[1];
    std::map<std::string,int> ids, lanes, epoch;
    std::ifstream cars(folder+"/ids.txt"), roads(folder+"/lanes.txt");
    std::string id;
    while (cars >> id) ids[id]=ids.size();
    while (roads >> id) lanes[id]=lanes.size();
    std::vector<std::string> cmd;
    for (int i=2; i<argc; ++i) cmd.push_back(argv[i]);
    gzFile positions=nullptr, queries=nullptr;
    std::map<std::string,Point> previous, middle;
    double sum2=0, maximum=0; uint64_t errors=0, excluded=0;
    std::vector<uint64_t> bins(10001,0);
    int chunk=-1;
    try {
        Simulation::start(cmd);
        while (Simulation::getMinExpectedNumber()>0 && Simulation::getTime()<Simulation::getEndTime()) {
            Simulation::step();
            int t=(int)Simulation::getTime();
            for (const auto& v: Simulation::getStartingTeleportIDList()) ++epoch[v];
            if ((t-1)/300 != chunk) {
                if (positions) { gzclose(positions); gzclose(queries); }
                chunk=(t-1)/300;
                positions=gzopen((folder+"/positions-"+std::to_string(chunk)+".bin.gz").c_str(),"wb6");
                queries=gzopen((folder+"/queries-"+std::to_string(chunk)+".jsonl.gz").c_str(),"wb6");
                if (!positions || !queries) throw std::runtime_error("cannot open output");
                std::cout << "SOFTWARE TEST chunk " << chunk << " time " << t << std::endl;
            }
            const auto active=Vehicle::getIDList();
            std::map<std::string,Point> now;
            std::string binary;
            if (t%2==0) { number(binary,t,4); number(binary,active.size(),4); }
            for (const auto& v: active) {
                auto p=Vehicle::getPosition(v); auto l=Vehicle::getLaneID(v);
                now[v]={p.x,p.y,l,epoch[v]};
                if (t%2==0) {
                    if (!ids.count(v) || !lanes.count(l)) throw std::runtime_error("unlisted car or lane");
                    number(binary,ids.at(v),2); number(binary,lanes.at(l),4);
                    number(binary,std::lround(p.x*10),4); number(binary,std::lround(p.y*10),4);
                    number(binary,std::lround(Vehicle::getAngle(v)*10),2);
                    number(binary,std::lround(Vehicle::getSpeed(v)*100),2);
                    number(binary,std::lround(Vehicle::getWaitingTime(v)),2);
                    number(binary,std::lround(Vehicle::getTimeLoss(v)*10),2);
                    number(binary,Vehicle::getRouteIndex(v),2); number(binary,epoch[v],2);
                    if (previous.count(v) && middle.count(v)) {
                        auto a=previous[v], b=middle[v];
                        if (a.epoch==epoch[v] && a.lane==l && b.lane==l) {
                            double e=std::hypot(b.x-(a.x+p.x)/2,b.y-(a.y+p.y)/2);
                            ++errors; sum2+=e*e; maximum=std::max(maximum,e);
                            ++bins[std::min(10000,(int)std::ceil(e*100))];
                        } else ++excluded;
                    } else ++excluded;
                }
            }
            if (t%2==0) { line(positions,binary); previous=std::move(now); }
            else middle=std::move(now);
            if (t%5==0) {
                std::set<std::string> detailed;
                for (const auto& v: active) if (Vehicle::getWaitingTime(v)>10) detailed.insert(v);
                // Include every close standing leader, even if its stop is younger.
                std::vector<std::string> todo(detailed.begin(),detailed.end());
                for (size_t i=0; i<todo.size(); ++i) {
                    const auto lead=Vehicle::getLeader(todo[i],100);
                    if (!lead.first.empty() && lead.second<=Vehicle::getMinGap(todo[i])+1 &&
                        Vehicle::getSpeed(lead.first)<0.1 && detailed.insert(lead.first).second)
                        todo.push_back(lead.first);
                }
                std::ostringstream o;
                o << "{\"time\":" << t << ",\"cars\":{";
                bool comma=false;
                for (const auto& v: detailed) {
                    if (comma) o << ','; comma=true;
                    o << std::quoted(v) << ':' << evidence(v);
                }
                o << "},\"pending\":["; comma=false;
                for (const auto& v: Simulation::getPendingVehicles()) {
                    if (comma) o << ','; comma=true; o << std::quoted(v);
                }
                o << "]}\n"; line(queries,o.str());
            }
        }
        Simulation::close(); gzclose(positions); gzclose(queries);
        std::ofstream stats(folder+"/interpolation.json");
        uint64_t cumulative=0; double p95=0;
        for (size_t i=0; i<bins.size(); ++i) { cumulative+=bins[i]; if (cumulative>=errors*0.95) { p95=i/100.; break; } }
        stats << "{\"status\":\"VERIFIED SOFTWARE TEST\",\"samples\":" << errors
              << ",\"excluded\":" << excluded << ",\"rms_m\":" << std::sqrt(sum2/std::max(uint64_t(1),errors))
              << ",\"p95_upper_m\":" << p95 << ",\"max_m\":" << maximum << "}\n";
    } catch (const std::exception& e) {
        if (positions) gzclose(positions); if (queries) gzclose(queries);
        if (Simulation::isLoaded()) Simulation::close();
        std::cerr << e.what() << std::endl; return 1;
    }
}
