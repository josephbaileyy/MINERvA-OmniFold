// Stand-ins for MINERvA's classes: made-up events from simple formulas (test_moved_dump.py has the same ones).
// Anything read for the wrong entry, or a weight asked for without its SetEntry, throws.
#pragma once
#include <cstdlib>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#include "Math/Vector4D.h"
#include "TError.h"
#include "TH1D.h"
struct MichelEvent {};
namespace PlotUtils {
struct ChainWrapper {
  explicit ChainWrapper(const char*) {}
  int Add(const std::string& f) { return f.find("missing") == std::string::npos ? 1 : 0; }
  long long GetEntries() const { const char* n = std::getenv("MOCK_N"); return n ? std::atoll(n) : 6000; }
};
struct MinervaUniverse {
  static void SetNuEConstraint(bool) { new TH1D("late", "", 1, 0, 1); }  // the library loads histograms late
  static void SetPlaylist(const std::string&) {}
  static void SetAnalysisNuPDG(int) {}
  static void SetNFluxUniverses(int) {}
  static void SetZExpansionFaReweight(bool) {}
  static void RPAMaterials(bool) {}
  static std::string GetTreeName() { return "MasterAnaDev"; }
};
}  // namespace PlotUtils
struct CVUniverse {
  static bool& truthMode() { static bool t = false; return t; }
  static void SetTruth(bool t) { truthMode() = t; }
  int id; bool lateral; long long e = -1;   // id: 0 central, 1..175 weight-only, 1000..1009 shifted
  explicit CVUniverse(PlotUtils::ChainWrapper*, int i = 0, bool l = false) : id(i), lateral(l) {}
  virtual ~CVUniverse() {}
  void SetEntry(long long i) { e = i; if (i == 50 && std::getenv("MOCK_ROOT_ERROR")) ::Error("TBranch::GetEntry", "a damaged block"); }
  bool IsVerticalOnly() const { return !lateral; }
  long long at() const { if (e < 0) throw std::logic_error("read before SetEntry"); return e; }
  int k() const { return lateral ? id - 1000 : 0; }
  void need(bool truth) const { if (truthMode() != truth) throw std::logic_error("read in the wrong mode"); }
  double GetMuonPTTrue() const { need(true); return (at() % 50) * 0.1 + (lateral && k() >= 8 ? 0.25 : 0.0); }
  double GetMuonPzTrue() const { need(true); return 1.0 + at() % 67; }
  double GetEAvailableTrue() const { need(true); return 3.0 * at() + 100000.0 * k(); }
  double Getq3True() const { need(true); return 5.0 * at() + 100000.0 * k(); }
  double GetTrueExperimentersW() const { need(true); return 7.0 * at() + 100000.0 * k(); }
  double GetThetalepTrue() const { return 0.001 * at(); }
  double GetMuonPT() const { need(false); return 0.01 * (at() % 500) + 0.1 * k(); }
  double GetMuonPz() const { need(false); return 0.02 * at() + k(); }
  double NewEavail() const { need(false); return 11.0 * at(); }
  double RecoQ3() const { need(false); return 13.0 * at() + k(); }
  double RecoW() const { need(false); return 17.0 * at() + k(); }
  int GetTruthNuPDG() const { return at() % 7 == 0 ? -14 : 14; }
  int GetCurrent() const { return at() % 11 == 0 ? 2 : 1; }
  int GetNChargedPionsTrue() const { return at() % 4; }
  ROOT::Math::XYZTVector GetTrueVertex() const { return {1.0 * at(), 2.0 * at(), 3.0 * at(), 0.0}; }
  // entries 400 and 404 of every 600 repeat the event number of the ones 300 before them
  int GetInt(const char* n) const {
    const std::string s(n); const long long m = at() % 600, i = m == 400 || m == 404 ? at() - 300 : at();
    if (s == "mc_run") return 110000;
    if (s == "mc_subrun") return static_cast<int>(i / 10);
    if (s == "mc_nthEvtInFile") return static_cast<int>(i % 10);
    throw std::logic_error("unknown int " + s);
  }
  double GetDouble(const char* n) const {   // a different number for each name; "_od" parts are negative (not filled)
    if (id) throw std::logic_error("recoil read from a variation");
    const std::string s(n); double v = 0; for (char c : s) v = v * 1.1 + c;
    return s.size() > 3 && s.substr(s.size() - 3) == "_od" ? -9999.0 : v + at();
  }
  std::vector<double> GetTrackerECALMuFuzz() const { return {1.0 * at(), 0.5}; }
};
namespace PlotUtils {
template <class U, class E> struct Cut { virtual ~Cut() {} };
struct Passed { bool ok; bool all() const { return ok; } };
template <class U, class E> struct Cutter {
  typedef std::vector<std::unique_ptr<Cut<U, E>>> reco_t; typedef reco_t truth_t;
  size_t n[4];
  Cutter(reco_t&& p, reco_t&& s, truth_t&& d, truth_t&& f) : n{p.size(), s.size(), d.size(), f.size()} {
    if (n[0] != 6 || n[1] != 0 || n[2] != 2 || n[3] != 6) throw std::logic_error("cuts missing");
  }
  Passed isMCSelected(const U& u, E&, double) const { u.need(false); return {(u.at() + u.k()) % 2 == 0}; }
  bool isSignal(const U& u, double) const { return u.at() % 7 != 0 && u.at() % 11 != 0; }
  bool isEfficiencyDenom(const U& u, double) const {
    const long long i = u.at(); const double pz = 1.0 + i % 67;
    return i % 3 != 0 && i % 5 != (u.k() + 1) % 5 && pz >= 1.5 && pz <= 60 && i % 50 <= 45;
  }
};
template <class U, class E> struct Reweighter { virtual ~Reweighter() {} };
template <class U, class E> struct Model {
  const U* u = nullptr; long long e = -1; bool t = false; size_t n;
  explicit Model(std::vector<std::unique_ptr<Reweighter<U, E>>>&& t) : n(t.size()) { if (n != 5) throw std::logic_error("tune"); }
  void SetEntry(const U& v, const E&) { u = &v; e = v.at(); t = U::truthMode(); }
  double GetWeight(const U& v, const E&) const {
    if (&v != u || v.at() != e || U::truthMode() != t) throw std::logic_error("weight without SetEntry");
    return 1.0 + 0.001 * v.id + 1e-6 * v.at() + (U::truthMode() ? 0.5 : 0.0);
  }
};
#define MOCK_RW(N) template <class U, class E> struct N : Reweighter<U, E> { N() {} N(bool, bool) {} };
MOCK_RW(FluxAndCVReweighter) MOCK_RW(GENIEReweighter) MOCK_RW(LowRecoil2p2hReweighter) MOCK_RW(MINOSEfficiencyReweighter) MOCK_RW(RPAReweighter)
}  // namespace PlotUtils
namespace reco {
#define MOCK_CUT(N) template <class U, class E> struct N : PlotUtils::Cut<U, E> { template <class... A> explicit N(A...) {} };
MOCK_CUT(ZRange) MOCK_CUT(Apothem) MOCK_CUT(MaxMuonAngle) MOCK_CUT(HasMINOSMatch) MOCK_CUT(NoDeadtime) MOCK_CUT(IsNeutrino)
}
#define MOCK_TCUT(N) template <class U> struct N : PlotUtils::Cut<U, MichelEvent> { template <class... A> explicit N(A...) {} };
namespace truth { MOCK_TCUT(IsNeutrino) MOCK_TCUT(IsCC) MOCK_TCUT(ZRange) MOCK_TCUT(Apothem) MOCK_TCUT(MuonAngle) MOCK_TCUT(PZMuMin) }
MOCK_TCUT(MaxPzMu) MOCK_TCUT(MaxPtMu)
inline std::map<std::string, std::vector<CVUniverse*>> GetStandardSystematics(PlotUtils::ChainWrapper* c) {
  std::map<std::string, std::vector<CVUniverse*>> m; m["cv"] = {new CVUniverse(c)};
  const int nv = std::getenv("MOCK_VERTICAL") ? std::atoi(std::getenv("MOCK_VERTICAL")) : 175;
  for (int i = 0; i < nv; ++i) m["Flux"].push_back(new CVUniverse(c, 1 + i));
  const int nr = std::getenv("MOCK_RVP") ? std::atoi(std::getenv("MOCK_RVP")) : 2;      // the library makes this repeated pair too
  for (int i = 0; i < nr; ++i) m[std::getenv("MOCK_PREFIX") ? "GENIE_Rvp1pi" : "Rvp1pi"].push_back(new CVUniverse(c, 500 + i));
  for (int i = 0; i < 10; ++i) m[i % 2 ? "Muon_Energy_MINOS" : "Beam-Angle X"].push_back(new CVUniverse(c, 1000 + i, true));
  return m;
}
