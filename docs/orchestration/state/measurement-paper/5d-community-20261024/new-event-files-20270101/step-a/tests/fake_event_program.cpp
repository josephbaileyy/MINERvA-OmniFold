// Stand-in for runEventLoopOmniFold in the tests: the real StepATables.h with a small universe, model, and cutter on made-up files, and version 2's ordinary output in the same form.
// Settings for planted failures: FAKE_WEIGHT, FAKE_TRUTH, FAKE_DATA (the ordinary run differs), FAKE_CUT (the cuts disagree), FAKE_BKG (the ordinary run has one background row less), FAKE_MODES (signal depends on the mode), FAKE_CRASH=<part of the name of the first data file>.
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <set>
#include <tuple>

#include "TLeaf.h"
#include "event/StepATables.h"

struct Chain {
  TChain t; std::vector<std::string> files; std::set<std::string> asked;
  Chain(const char* tree, const char* list) : t(tree) { std::ifstream f(list); std::string s; while (f >> s) { t.Add(s.c_str()); files.push_back(s); } t.GetEntries(); }
  Long64_t GetEntries() { return t.GetEntries(); }
  TChain* GetChain() { return &t; }
};
struct Event {};
struct Universe {
  static bool truth; static void SetTruth(bool b) { truth = b; }
  Chain* c; Long64_t row = 0;
  explicit Universe(Chain* c) : c(c) {}
  void SetEntry(Long64_t i) { row = i; }
  TLeaf* Leaf(const char* n) const {
    // in the library's order: a column asked for the first time is looked up in the file that is open now, and only then the row is loaded
    if (c->asked.insert(n).second && !c->t.GetTree()->GetLeaf(n)) { std::cerr << "Can't find branch " << n << "\nCan't find branch " << n << ". Bailing\n"; std::exit(1); }
    const Long64_t k = c->t.LoadTree(row); TLeaf* l = c->t.GetLeaf(n);
    if (!l) { std::cerr << "Can't find branch " << n << ". Bailing\n"; std::exit(1); }
    if (l->GetLeafCount()) l->GetLeafCount()->GetBranch()->GetEntry(k);
    l->GetBranch()->GetEntry(k); return l;
  }
  double GetDouble(const char* n) const { return Leaf(n)->GetValue(); }
  int GetInt(const char* n) const { return (int)Leaf(n)->GetValue(); }
  int GetVecElemInt(const char* n, int i) const { return (int)Leaf(n)->GetValue(i); }
  std::vector<double> GetVecDouble(const char* n) const { TLeaf* l = Leaf(n); std::vector<double> v; for (int i = 0; i < l->GetLen(); ++i) v.push_back(l->GetValue(i)); return v; }
  double GetMuonPT() const { return GetDouble("mu_a"); }
  double GetMuonPz() const { return GetDouble("mu_b"); }
  double GetThetamu() const { return GetDouble("mu_c"); }
  bool IsMinosMatchMuon() const { return GetInt("isMinosMatchTrack") == 1; }
  std::vector<double> GetTrackerECALMuFuzz() const { return {1., 2.}; }
  double NewEavail() const { return 1.17 * (GetDouble("blob_recoil_E_tracker") - 1. + GetDouble("blob_recoil_E_ecal") - 2.); }
  double RecoQ3() const { return GetDouble("MasterAnaDev_recoil_E") + 7.; }
  double RecoW() const { return GetDouble("MasterAnaDev_recoil_E") + 900.; }
  double GetMuonPTTrue() const { return GetDouble("mc_a"); }
  double GetMuonPzTrue() const { return GetDouble("mc_b"); }
  double GetEAvailableTrue() const { return GetDouble("mc_c"); }
  double Getq3True() const { return GetDouble("mc_d"); }
  double GetTrueExperimentersW() const { return GetDouble("mc_e"); }
};
bool Universe::truth = false;
struct Reweighter { double GetWeight(const Universe& u, const Event&) const { return Universe::truth ? 1. : u.GetDouble("mw"); } };
struct Model {                          // as MINERvA's: the value of SetEntry counts, whatever the mode is afterwards
  double w = 0; Reweighter r;
  void SetEntry(const Universe& u, const Event& e) { w = u.GetDouble("mc_w") * r.GetWeight(u, e); if (getenv("FAKE_NOWEIGHT") && u.GetInt("mc_nthEvtInFile") == 7) w = NAN; }
  double GetWeight(const Universe&, const Event&) const { return w; }
};
struct Cut { int k; bool passesCut(const Universe& u, Event&) {
  const std::vector<double> v = k < 2 ? u.GetVecDouble("vtx") : std::vector<double>(3);
  switch (k) { case 0: return v[2] >= 5980 && v[2] <= 8422;
    case 1: return std::fabs(v[1]) < -1. / std::sqrt(3.) * std::fabs(v[0]) + 2. * 850. / std::sqrt(3.) && std::fabs(v[0]) < 850.;
    case 2: return u.GetThetamu() < 0.35; case 3: return u.IsMinosMatchMuon(); case 4: return u.GetInt("dead") <= 1; default: return u.GetDouble("qp") < 0; } } };
struct Answer { bool b; bool all() const { return b; } };
struct Cutter {
  std::vector<Cut*> c;
  Answer isDataSelected(const Universe& u, Event& e) { for (size_t i = getenv("FAKE_CUT") ? 1 : 0; i < c.size(); ++i) if (!c[i]->passesCut(u, e)) return {false}; return {true}; }
  Answer isMCSelected(const Universe& u, Event& e, double) { return isDataSelected(u, e); }
  bool isSignal(const Universe& u, double) { return u.GetInt("mc_signal") > 0 && (Universe::truth || !getenv("FAKE_MODES")); }
  bool isEfficiencyDenom(const Universe& u, double) { return u.GetInt("mc_signal") == 1; }
};

int main(int argc, char** argv) {
  const char* own = getenv("MPARAMFILESROOT"); const char* data = getenv("MPARAMFILES");
  if (argc != 3 || !own || !data || std::string(data) != std::string(own) + "/data" || !strstr(own, "/shm/")) { std::cerr << "not the private parameter folder\n"; return 1; }
  Chain truth("Truth", argv[2]), reco("MasterAnaDev", argv[2]), dat("MasterAnaDev", argv[1]);
  if (const char* x = getenv("FAKE_CRASH")) if (strstr(dat.files[0].c_str(), x)) { std::cerr << "Error: made-up crash\n"; return 1; }
  Universe tu(&truth), ru(&reco), du(&dat);
  std::vector<Cut*> cuts; for (int i = 0; i < 6; ++i) cuts.push_back(new Cut{i});
  Cutter cutter{cuts}; Model model; Reweighter minos;
  if (const char* x = getenv("FAKE_LATE")) if (strstr(dat.files[0].c_str(), x)) std::cerr << "Can't find branch made_up\n";      // what the library says at a file change; it goes on and ends well
  std::cout << "selected 4711 events\n";                       // must never reach the job's log
  if (const char* to = getenv("MNV101_STEP_A")) {
    if (!getenv("MNV101_SKIP_SYST")) return 1;
    return stepa::Run<Universe, Event>(&truth, &tu, &reco, &ru, &dat, &du, cutter, cuts, model, &minos, 5980, 8422, 850, [](int r, int s, int n) { return (uint64_t(r) * 100000000ULL + uint64_t(s)) * 100000000ULL + uint64_t(n); }, to);
  }
  if (!getenv("MNV101_DUMP_UNIVERSES") && !getenv("MNV101_DISABLE_TRUTH_MISSES")) return 1;
  TFile* out = TFile::Open("runEventLoopOmniFold.root", "RECREATE");
  double a, b, c, d, e, f; UChar_t pass = 1; Event ev;
  auto book = [&](const char* n, std::vector<const char*> v) { out->cd(); TTree* t = new TTree(n, ""); double* x[] = {&a, &b, &c, &d, &e, &f}; for (size_t i = 0; i < v.size(); ++i) t->Branch(v[i], x[i]); return t; };
  auto see = [&](Universe& u) { a = u.GetMuonPT(); b = u.GetMuonPz(); c = u.NewEavail() / 1000.; d = u.RecoQ3() / 1000.; e = u.RecoW() / 1000.; };
  std::set<std::tuple<int, int, int>> seen, seenReco;
  auto key = [](Universe& u) { return std::make_tuple(u.GetInt("mc_run"), u.GetInt("mc_subrun"), u.GetInt("mc_nthEvtInFile")); };
  TTree* td = book("mc_truth_denom", {"MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "w_truth"});
  for (Long64_t i = 0; i < truth.GetEntries(); ++i) {
    Universe::SetTruth(true); tu.SetEntry(i); model.SetEntry(tu, ev);
    if (!cutter.isEfficiencyDenom(tu, 1) || !seen.insert(key(tu)).second) continue;
    a = tu.GetMuonPTTrue(); b = tu.GetMuonPzTrue(); c = tu.GetEAvailableTrue() / 1000.; d = tu.Getq3True() / 1000.; e = tu.GetTrueExperimentersW() / 1000.; f = model.GetWeight(tu, ev);
    if (td->GetEntries() == 3 && getenv("FAKE_TRUTH")) f = std::nextafter(f, 9.);
    td->Fill();
  }
  TTree* ts = book("mc_signal_reco", {"sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W", "w_reco"}); ts->Branch("sim_pass", &pass);
  TTree* tb = book("mc_background", {"sim_background", "sim_background_pz", "sim_background_eavail", "sim_background_q3", "sim_background_W", "w_bkg"});
  int skipped = 0;
  for (Long64_t i = 0; i < reco.GetEntries(); ++i) {
    Universe::SetTruth(false); ru.SetEntry(i); model.SetEntry(ru, ev); f = model.GetWeight(ru, ev); see(ru);
    if (i > 50 && getenv("FAKE_WEIGHT")) f = std::nextafter(f, 9.);
    pass = cutter.isMCSelected(ru, ev, f).all();
    if (cutter.isEfficiencyDenom(ru, 1)) { if (!seen.count(key(ru)) || !seenReco.insert(key(ru)).second) continue; if (!pass) a = b = c = d = e = -9999.; ts->Fill(); } else if (pass && !(getenv("FAKE_BKG") && tb->GetEntries() == 2 && !skipped++)) tb->Fill();
  }
  TTree* tt = book("data", {"measured", "measured_pz", "measured_eavail", "measured_q3", "measured_W"});
  for (Long64_t i = 0; i < dat.GetEntries(); ++i) { du.SetEntry(i); if (!cutter.isDataSelected(du, ev).all() || (i > 60 && getenv("FAKE_DATA"))) continue; see(du); tt->Fill(); }
  out->cd(); out->Write(); out->Close();
  if (getenv("MNV101_LIST_COLUMNS"))
    for (const char* w : {"truth\nNumber of branches: 2\nPrint list of branch names\n         0    mc_w\n         1    mc_rare\n", "mc\nNumber of branches: 1\nPrint list of branch names\n         0    vtx\n",
                          "data\nNumber of branches: 1\nPrint list of branch names\n         0    vtx\n"}) std::cout << "COLUMNS " << w << "end of list\n";
  return 0;
}
