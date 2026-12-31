// C6aColumns: extra columns per selected simulated event for the first look at neutrons and the ECAL (test C6a).
// Rules: hub/science/c1/FIRST-LOOK-RULES.md; names and units: hub/science/c1/C6A-INTERFACE.md. All energies in MeV.
//
//   q0              MasterAnaDev_recoil_E
//   A_low|mid|high  neutrons' part of NewEavail(): NewEavail * E_s / (tracker + ECAL), E_s = the group's tracker + ECAL
//                   energy; the muon's extra energy is shared in proportion (kProRata in SpeciesResponseUniverse.h);
//                   0 if tracker + ECAL is not above 0
//   A_ecal          1.17 * (blob_recoil_E_ecal - the muon's extra energy in the ECAL)
//   P_low|mid|high  part_response_recoil_allNonMuonClusters_<group>_neutron, _id + _od
//   P_ecal          part_response_recoil_allNonMuonClusters_ecal_<name>, summed over the ten names below
//   P               part_response_recoil_allNonMuonClusters_<name>, _id + _od, summed over the same ten names
//   raw             blob_recoil_E_tracker + blob_recoil_E_ecal, to count the events without any
//   W_total         MINERvA's own correction of the neutrons' total cross section (GeantNeutronCVReweighter), given by the caller
//   KE_n            true kinetic energy of the fastest neutron that leaves the nucleus; 0 if there is none
//   dev_*           relative deviations for checks 2 and 3, one per event
// Negative file values are the files' defaults and count as 0 in every part and every check. NewEavail and A_ecal use the
// totals as CVUniverse does, so that they stay equal to the existing event file.
#ifndef C6ACOLUMNS_H
#define C6ACOLUMNS_H

#include <cmath>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "event/CVUniverse.h"

namespace c6a {

// The ten names. low_proton, mid_proton, and high_proton are parts of `proton` and must never be added here.
constexpr const char* kTen[] = {"proton", "meson", "em", "other", "low_neutron",
                                "mid_neutron", "high_neutron", "xtalk", "muon", "none"};
// The nine parts of blob_recoil_E_tracker and blob_recoil_E_ecal.
constexpr const char* kNine[] = {"p", "meson", "em", "other", "lown", "midn", "highn", "xtalk", "mu"};
constexpr const char* kPart = "part_response_recoil_allNonMuonClusters_";
constexpr const char* kTotal = "part_response_total_recoil_passive_allNonMuonClusters_";
constexpr double kUnset = -9999.0;
constexpr double kNeutronMass = 939.565;  // MeV, as in MnvHadronReweight.h

struct Values {
  double q0, A_low, A_mid, A_high, A_ecal, P_low, P_mid, P_high, P_ecal, P, vtx_z, raw, W_total, KE_n;
  double dev_tracker, dev_ecal, dev_P, dev_P_ecal, dev_proton;

  // Every column with its name: the one list that naming, filling, and resetting use.
  std::vector<std::pair<const char*, double*>> All() {
    return {{"q0", &q0}, {"A_low", &A_low}, {"A_mid", &A_mid}, {"A_high", &A_high}, {"A_ecal", &A_ecal},
            {"P_low", &P_low}, {"P_mid", &P_mid}, {"P_high", &P_high}, {"P_ecal", &P_ecal}, {"P", &P},
            {"vtx_z", &vtx_z}, {"raw", &raw}, {"W_total", &W_total}, {"KE_n", &KE_n}, {"dev_tracker", &dev_tracker}, {"dev_ecal", &dev_ecal}, {"dev_P", &dev_P},
            {"dev_P_ecal", &dev_P_ecal}, {"dev_proton", &dev_proton}};
  }
  void Reset() { for (auto& c : All()) *c.second = kUnset; }
};

// |sum - total| / total; 0 if both are 0; infinite if there is a sum but no total.
inline double Deviation(double sum, double total) {
  if (!std::isfinite(sum) || !std::isfinite(total)) return std::numeric_limits<double>::infinity();
  if (total == 0.0) return sum == 0.0 ? 0.0 : std::numeric_limits<double>::infinity();
  return std::fabs(sum - total) / total;
}

template <class Universe>
double Positive(const Universe& u, const std::string& branch) {
  const double v = u.GetDouble(branch.c_str());
  return v < 0.0 ? 0.0 : v;  // a value that isn't a number passes through, so that the checks see it
}

template <class Universe>
double IdOd(const Universe& u, const std::string& stem) { return Positive(u, stem + "_id") + Positive(u, stem + "_od"); }

// One part of the recoil, tracker + ECAL.
template <class Universe>
double Blob(const Universe& u, const std::string& part) {
  return Positive(u, "blob_recoil_E_tracker_" + part) + Positive(u, "blob_recoil_E_ecal_" + part);
}

template <class Universe>
double FastestNeutron(const Universe& u) {
  double ke = 0.0;
  const int n = u.GetInt("mc_nFSPart");
  for (int i = 0; i < n; ++i)
    if (u.GetVecElemInt("mc_FSPartPDG", i) == 2112) ke = std::fmax(ke, u.GetVecElem("mc_FSPartE", i) - kNeutronMass);
  return ke;
}

// The caller's weight. MINERvA's function throws on a value that isn't a number: that must not stop the pass, so the event gets
// the unset value, which the Python part counts.
template <class Reweighter, class Universe, class Event>
double WeightOrUnset(const Reweighter& r, const Universe& u, const Event& e) {
  try { return r.GetWeight(u, e); } catch (...) { return kUnset; }
}

template <class Universe>
void Compute(const Universe& u, double w_total, Values& v) {
  const std::string part(kPart), total(kTotal);
  const double tracker = u.GetDouble("blob_recoil_E_tracker"), ecal = u.GetDouble("blob_recoil_E_ecal");
  const double eavail = u.NewEavail(), raw = tracker + ecal;

  v.raw = raw;
  v.W_total = w_total;
  v.KE_n = FastestNeutron(u);
  v.q0 = u.GetDouble("MasterAnaDev_recoil_E");
  v.A_low = raw > 0.0 ? eavail * (Blob(u, "lown") / raw) : 0.0;
  v.A_mid = raw > 0.0 ? eavail * (Blob(u, "midn") / raw) : 0.0;
  v.A_high = raw > 0.0 ? eavail * (Blob(u, "highn") / raw) : 0.0;
  v.A_ecal = 1.17 * (ecal - u.GetTrackerECALMuFuzz()[1]);
  v.P_low = IdOd(u, part + "low_neutron");
  v.P_mid = IdOd(u, part + "mid_neutron");
  v.P_high = IdOd(u, part + "high_neutron");
  v.P = v.P_ecal = 0.0;
  for (const char* s : kTen) {
    v.P += IdOd(u, part + s);
    v.P_ecal += Positive(u, part + "ecal_" + s);
  }
  v.vtx_z = u.GetVertex().Z();

  double nine_tracker = 0.0, nine_ecal = 0.0;
  for (const char* s : kNine) {
    nine_tracker += Positive(u, std::string("blob_recoil_E_tracker_") + s);
    nine_ecal += Positive(u, std::string("blob_recoil_E_ecal_") + s);
  }
  v.dev_tracker = Deviation(nine_tracker, tracker < 0.0 ? 0.0 : tracker);
  v.dev_ecal = Deviation(nine_ecal, ecal < 0.0 ? 0.0 : ecal);
  v.dev_P = Deviation(v.P, IdOd(u, total.substr(0, total.size() - 1)));
  v.dev_P_ecal = Deviation(v.P_ecal, Positive(u, total + "ecal"));
  v.dev_proton = Deviation(IdOd(u, part + "low_proton") + IdOd(u, part + "mid_proton") + IdOd(u, part + "high_proton"),
                           IdOd(u, part + "proton"));
}

template <class Tree>
void Attach(Tree* tree, Values& v) {
  for (auto& c : v.All()) tree->Branch((std::string("c6a_") + c.first).c_str(), c.second);
}

}  // namespace c6a

#endif  // C6ACOLUMNS_H
