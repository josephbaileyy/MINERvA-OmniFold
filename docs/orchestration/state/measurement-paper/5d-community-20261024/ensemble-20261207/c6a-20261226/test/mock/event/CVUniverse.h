// Stand-in for MINERvA's CVUniverse, for testing C6aColumns.h without ROOT. NewEavail and the muon's extra energy follow
// MINERvA101/MINERvA-101-Cross-Section/event/CVUniverse.h, with that energy given directly. It records every name that is read.
#ifndef CVUNIVERSE_H
#define CVUNIVERSE_H
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
struct Point { double z; double Z() const { return z; } };
class CVUniverse {
 public:
  std::map<std::string, double> d;
  std::vector<std::pair<int, double>> fs;   // code and total energy of the particles that leave the nucleus
  std::vector<double> fuzz{0.0, 0.0};
  double z = 0.0;
  mutable std::set<std::string> read;
  double GetDouble(const char* n) const {
    read.insert(n);
    auto it = d.find(n);
    if (it == d.end()) throw std::runtime_error(std::string("missing branch ") + n);
    return it->second;
  }
  int GetInt(const char* n) const { if (std::string(n) != "mc_nFSPart") throw std::runtime_error(n); return fs.size(); }
  int GetVecElemInt(const char* n, int i) const { if (std::string(n) != "mc_FSPartPDG") throw std::runtime_error(n); return fs.at(i).first; }
  double GetVecElem(const char* n, int i) const { if (std::string(n) != "mc_FSPartE") throw std::runtime_error(n); return fs.at(i).second; }
  std::vector<double> GetTrackerECALMuFuzz() const { return fuzz; }
  Point GetVertex() const { return {z}; }
  double NewEavail() const {
    const double t = GetDouble("blob_recoil_E_tracker") - fuzz[0], e = GetDouble("blob_recoil_E_ecal") - fuzz[1];
    return (t + e) * 1.17;
  }
};
#endif
