// Tests of C6aColumns.h on made-up events. Prints the branch names it read, one per line, then PASS.
#include <cstdlib>
#include <iostream>
#include "event/C6aColumns.h"
static int bad = 0;
#define CHECK(x) do { if (!(x)) { std::cerr << "FAIL line " << __LINE__ << ": " #x "\n"; ++bad; } } while (0)
static bool near(double a, double b) { return std::fabs(a - b) <= 1e-12 * (1 + std::fabs(b)); }
static const std::string PR = "part_response_recoil_allNonMuonClusters_", TOT = "part_response_total_recoil_passive_allNonMuonClusters_";

// Every part has another value, so that a swapped name shows. Sums are made to fit.
static CVUniverse event() {
  CVUniverse u;
  double t = 0, e = 0, id = 0, od = 0, ec = 0;
  int i = 0;
  for (const char* s : {"p", "meson", "em", "other", "lown", "midn", "highn", "xtalk", "mu"}) {
    ++i;
    t += u.d[std::string("blob_recoil_E_tracker_") + s] = 10.0 * i + i * i;
    e += u.d[std::string("blob_recoil_E_ecal_") + s] = 3.0 * i + 0.5 * i * i;
  }
  i = 0;
  for (const char* s : {"proton", "meson", "em", "other", "low_neutron", "mid_neutron", "high_neutron", "xtalk", "muon", "none"}) {
    ++i;
    id += u.d[PR + s + "_id"] = 20.0 * i + i * i;
    od += u.d[PR + s + "_od"] = 2.0 * i + 0.25 * i * i;
    ec += u.d[PR + "ecal_" + s] = 5.0 * i + 0.125 * i * i;
  }
  u.d[PR + "low_proton_id"] = 4; u.d[PR + "mid_proton_id"] = 6; u.d[PR + "high_proton_id"] = 11;        // 21
  u.d[PR + "low_proton_od"] = 0.25; u.d[PR + "mid_proton_od"] = 0.75; u.d[PR + "high_proton_od"] = 1.25;  // 2.25
  u.d["blob_recoil_E_tracker"] = t; u.d["blob_recoil_E_ecal"] = e;
  u.d[TOT + "id"] = id; u.d[TOT + "od"] = od; u.d[TOT + "ecal"] = ec;
  u.d["MasterAnaDev_recoil_E"] = 1234.5;
  u.fuzz = {17.0, 9.0}; u.z = 6543.25;
  return u;
}
struct Tree { std::vector<std::string> names; std::vector<double*> at; void Branch(const char* n, double* p) { names.push_back(n); at.push_back(p); } };

int main() {
  c6a::Values v;
  { // the ordinary event, against numbers worked out by hand
    CVUniverse u = event(); c6a::Compute(u, 1.5, v);
    const double raw = u.d["blob_recoil_E_tracker"] + u.d["blob_recoil_E_ecal"], ea = u.NewEavail();
    CHECK(raw == 735.0 + 277.5); CHECK(near(ea, 1.17 * (1012.5 - 26.0)));
    CHECK(v.q0 == 1234.5); CHECK(v.vtx_z == 6543.25); CHECK(v.raw == 1012.5);
    CHECK(near(v.A_low, ea * (75.0 + 27.5) / 1012.5));
    CHECK(near(v.A_mid, ea * (96.0 + 36.0) / 1012.5));
    CHECK(near(v.A_high, ea * (119.0 + 45.5) / 1012.5));
    CHECK(near(v.A_ecal, 1.17 * (277.5 - 9.0)));
    CHECK(near(v.P_low, 125.0 + 16.25)); CHECK(near(v.P_mid, 156.0 + 21.0)); CHECK(near(v.P_high, 189.0 + 26.25));
    CHECK(near(v.P, 1485.0 + 206.25)); CHECK(near(v.P_ecal, 275.0 + 48.125));
    for (double x : {v.dev_tracker, v.dev_ecal, v.dev_P, v.dev_P_ecal, v.dev_proton}) CHECK(x < 1e-12);
    for (const auto& n : u.read) std::cout << n << "\n";
  }
  { // each check sees a wrong total of its own, and no other check does
    const char* key[] = {"blob_recoil_E_tracker", "blob_recoil_E_ecal"};
    for (int k = 0; k < 2; ++k) { CVUniverse u = event(); u.d[key[k]] *= 1.001; c6a::Compute(u, 1.5, v);
      CHECK((v.dev_tracker > 9e-4) == (k == 0)); CHECK((v.dev_ecal > 9e-4) == (k == 1)); CHECK(v.dev_P < 1e-12); }
    { CVUniverse u = event(); u.d[TOT + "od"] *= 1.01; c6a::Compute(u, 1.5, v); CHECK(v.dev_P > 1e-4); CHECK(v.dev_P_ecal < 1e-12); }
    { CVUniverse u = event(); u.d[TOT + "ecal"] *= 1.01; c6a::Compute(u, 1.5, v); CHECK(v.dev_P_ecal > 1e-3); CHECK(v.dev_P < 1e-12); }
    { CVUniverse u = event(); u.d[PR + "mid_proton_id"] += 1; c6a::Compute(u, 1.5, v); CHECK(v.dev_proton > 1e-2); CHECK(v.dev_P < 1e-12); }
  }
  { // negative defaults count as 0 everywhere
    CVUniverse u = event();
    u.d["blob_recoil_E_tracker_midn"] = -9999; u.d["blob_recoil_E_tracker"] -= 96.0;
    u.d[PR + "none_id"] = -1; u.d[TOT + "id"] -= 300.0; u.d[PR + "ecal_none"] = -1; u.d[TOT + "ecal"] -= 62.5;
    c6a::Compute(u, 1.5, v);
    CHECK(near(v.A_mid, u.NewEavail() * 36.0 / 916.5)); CHECK(near(v.P, 1391.25)); CHECK(near(v.P_ecal, 260.625));
    for (double x : {v.dev_tracker, v.dev_P, v.dev_P_ecal}) CHECK(x < 1e-12);
  }
  { // no recoil energy at all: 0, not a division by 0
    CVUniverse u = event(); for (auto& p : u.d) p.second = 0; u.fuzz = {0, 0}; c6a::Compute(u, 1.5, v);
    for (double x : {v.A_low, v.A_mid, v.A_high, v.A_ecal, v.P, v.P_ecal, v.dev_tracker, v.dev_ecal, v.dev_P, v.dev_P_ecal, v.dev_proton}) CHECK(x == 0);
    u.d[PR + "em_id"] = 5; c6a::Compute(u, 1.5, v); CHECK(std::isinf(v.dev_P));   // a sum without a total
  }
  { // a value that isn't a number must fail its check, not vanish
    CVUniverse u = event(); u.d["blob_recoil_E_ecal_em"] = std::nan(""); c6a::Compute(u, 1.5, v); CHECK(std::isinf(v.dev_ecal));
  }
  { // the fastest neutron, wherever it stands; other particles, antineutrons and a neutron below its mass don't count
    CVUniverse u = event(); c6a::Compute(u, 0.75, v); CHECK(v.KE_n == 0); CHECK(v.W_total == 0.75);
    u.fs = {{13, 5000.0}, {2112, 949.565}, {2112, 1039.565}, {2112, 940.565}, {2212, 3000.0}, {-2112, 4000.0}}; c6a::Compute(u, 1.0, v); CHECK(near(v.KE_n, 100.0));
    u.fs = {{2112, 939.0}}; c6a::Compute(u, 1.0, v); CHECK(v.KE_n == 0);
  }
  { // a weight, or the unset value if MINERvA's function throws, as it does with `throw 66`
    struct { double GetWeight(const CVUniverse&, int e) const { if (e == 66) throw 66; return 1.25; } } r; CVUniverse u = event();
    CHECK(c6a::WeightOrUnset(r, u, 1) == 1.25); CHECK(c6a::WeightOrUnset(r, u, 66) == c6a::kUnset);
  }
  { // names and reset
    Tree t; c6a::Attach(&t, v); CHECK(t.names.size() == 19); CHECK(sizeof(c6a::Values) == 19 * sizeof(double));
    CHECK(t.names[0] == "c6a_q0" && t.at[0] == &v.q0); CHECK(t.names[4] == "c6a_A_ecal" && t.at[4] == &v.A_ecal);
    v.Reset(); for (double* p : t.at) CHECK(*p == c6a::kUnset);
  }
  if (bad) { std::cerr << bad << " checks failed\n"; return 1; }
  std::cout << "PASS\n"; return 0;
}
