// Quickest empty-road routes. A graph vertex is a directed street.
// Remove small vertices first. Save shortcuts so no shortest path is lost.
#include <algorithm>
#include <functional>
#include <queue>
#include <set>
#include <vector>
using namespace std;

using Time = long long;  // microseconds
using Item = pair<Time, int>;
const Time INF = 1LL << 60;
struct Arc {
    int from, to;
    Time time;
    int left, right;     // original turn if left == -1
};
using Graph = vector<vector<int>>;  // arc numbers by street

struct Search {
    vector<Time> dist;
    vector<int> parent, reached;
    explicit Search(int n) : dist(n, INF), parent(n) {}

    // The optional limits are only for finding alternatives to shortcuts.
    void run(int start, const Graph &graph, const vector<Arc> &arcs,
             int avoid = -1, Time limit = INF, int budget = 0) {
        for (int v : reached) dist[v] = INF;
        reached.clear();
        priority_queue<Item, vector<Item>, greater<Item>> queue;
        dist[start] = 0;
        reached.push_back(start);
        queue.emplace(0, start);
        while (!queue.empty()) {
            auto [time, v] = queue.top();
            queue.pop();
            if (time != dist[v]) continue;
            if (avoid >= 0 && --budget < 0) break;
            for (int i : graph[v]) {
                const Arc &a = arcs[i];
                int w = (v == a.from ? a.to : a.from);
                Time next = time + a.time;
                if (w == avoid || next > limit || next >= dist[w]) continue;
                if (dist[w] == INF) reached.push_back(w);
                dist[w] = next;
                parent[w] = i;
                queue.emplace(next, w);
            }
        }
    }
};

struct Step {
    Time distance;
    int street, arc, previous;
};
using Tree = vector<Step>;

struct Routes {
    vector<Tree> starts, ends;
    vector<int> position;
    vector<Arc> arcs;
    Graph out, in;
    Search forward, backward;
    explicit Routes(int n) : starts(n), ends(n), position(n), out(n), in(n), forward(n), backward(n) {}

    void add(int v, int w, Time time, int left = -1, int right = -1) {
        if (v == w) return;
        for (int i : out[v]) {
            if (arcs[i].to != w) continue;
            if (time < arcs[i].time) arcs[i] = {v, w, time, left, right};
            return;
        }
        out[v].push_back(arcs.size());
        in[w].push_back(arcs.size());
        arcs.push_back({v, w, time, left, right});
    }

    void prepare() {
        int n = out.size();
        vector<int> level(n);
        auto priority = [&](int v) {
            return int(in[v].size() * out[v].size()) + level[v];
        };
        set<pair<int,int>> order;
        for (int v = 0; v < n; ++v) order.emplace(priority(v), v);
        while (!order.empty()) {
            int v = order.begin()->second;
            order.erase(order.begin());
            set<int> neighbors;
            Time longest = 0;
            for (int i : in[v]) neighbors.insert(arcs[i].from);
            for (int i : out[v]) {
                neighbors.insert(arcs[i].to);
                longest = max(longest, arcs[i].time);
            }
            for (int w : neighbors) order.erase({priority(w), w});
            for (int i : in[v]) {
                int u = arcs[i].from;
                // Skipping a search can only create extra shortcuts.
                forward.run(u, out, arcs, v, arcs[i].time + longest, 80);
                for (int j : out[v]) {
                    int w = arcs[j].to;
                    Time via = arcs[i].time + arcs[j].time;
                    if (forward.dist[w] > via) add(u, w, via, i, j);
                }
            }
            // Only the removed vertex keeps the links to its neighbors.
            for (int i : in[v]) erase(out[arcs[i].from], i);
            for (int i : out[v]) erase(in[arcs[i].to], i);
            for (int w : neighbors) {
                level[w] = max(level[w], level[v] + 1);
                order.emplace(priority(w), w);
            }
        }
    }

    void unpack(int i, vector<int> &path) {
        Arc a = arcs[i];
        if (a.left < 0) {
            path.push_back(a.to);
        } else {
            unpack(a.left, path);
            unpack(a.right, path);
        }
    }

    // Each starting or ending street needs only one upward search.
    void fill(Tree &tree, Search &search, const Graph &graph, int root) {
        if (!tree.empty()) return;
        search.run(root, graph, arcs);
        auto &ids = search.reached;
        sort(ids.begin(), ids.end());
        tree.reserve(ids.size());
        for (int i = 0; i < int(ids.size()); ++i) position[ids[i]] = i;
        for (int v : ids) {
            int i = v == root ? -1 : search.parent[v];
            int prev = -1;
            if (i >= 0) prev = position[v == arcs[i].from ? arcs[i].to : arcs[i].from];
            tree.push_back({search.dist[v], v, i, prev});
        }
    }

    bool find(int s, int t, vector<int> &path) {
        Tree &a = starts[s], &b = ends[t];
        fill(a, forward, out, s);
        fill(b, backward, in, t);
        Time best = INF;
        int x = -1, y = -1;
        // Find the cheapest meeting in the two sorted street lists.
        size_t i = 0, j = 0;
        while (i < a.size() && j < b.size()) {
            if (a[i].street < b[j].street) ++i;
            else if (a[i].street > b[j].street) ++j;
            else {
                Time time = a[i].distance + b[j].distance;
                if (time < best) {
                    best = time;
                    x = i;
                    y = j;
                }
                ++i;
                ++j;
            }
        }
        if (x < 0) return false;
        vector<int> first;
        for (; a[x].arc >= 0; x = a[x].previous) first.push_back(a[x].arc);
        path = {s};
        for (auto it = first.rbegin(); it != first.rend(); ++it) unpack(*it, path);
        for (; b[y].arc >= 0; y = b[y].previous) unpack(b[y].arc, path);
        return true;
    }
};

// Return the expanded street lists to Python for independent checks and counting.
extern "C" Routes *build(int n, int m, int *src, int *dst, Time *cost) {
    Routes *r = new Routes(n);
    for (int i = 0; i < m; ++i) r->add(src[i], dst[i], cost[i]);
    r->prepare();
    return r;
}
extern "C" void release(Routes *r) { delete r; }
extern "C" int routes(Routes *r, int n, int *s, int *t, int *offset, int *streets, int size) {
    vector<int> path;
    offset[0] = 0;
    for (int i = 0; i < n; ++i) {
        if (!r->find(s[i], t[i], path)) return -1;
        if (offset[i] + int(path.size()) > size) return 0;
        copy(path.begin(), path.end(), streets + offset[i]);
        offset[i+1] = offset[i] + path.size();
    }
    return 1;
}

// Count a car once at each junction, even if it passes twice.
extern "C" void count_cars(int n, int *offset, int *path, int *nodes, int size, int *counts) {
    vector<int> seen(size, -1);
    for (int i = 0; i < n; ++i) {
        for (int k = offset[i]; k < offset[i+1]-1; ++k) {
            int j = nodes[path[k]];
            if (seen[j] == i) continue;
            seen[j] = i;
            ++counts[j];
        }
    }
}
