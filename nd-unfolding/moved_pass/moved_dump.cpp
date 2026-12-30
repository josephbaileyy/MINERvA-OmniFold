// moved_dump: one run period's simulation files, read once, for the test of how the method should count the simulated
// events whose true muon is in the reported range but which fail the phase space (rule R of 2d-unfolding/oofvc).
//
//   moved_dump PLAYLIST MANIFEST OUT.root [MAX_ENTRIES]
//
// It mirrors runEventLoopOmniFold.cpp (cuts, model, order of calls) and 2d-unfolding/oofvc/oofvc_dump.cpp, and writes:
//   bkg    every entry that the central selection sends to mc_background, with its true muon, E_avail, q3 and W
//   moved  the rows of bkg that may move (numu CC, true muon inside the closed range), in the same order, with
//          - each weight-only variation's truth-mode and reco-mode weight (w_truth_<band>_<i>, w_reco_<band>_<i>),
//          - the recoil energies from which SpeciesResponseUniverse.h makes the detector-response versions (MeV, as in
//            the files): the total "q0", the ten parts "part_<p>", the five "blob_<b>", their totals and the muon fuzz
//   lat    for each of the ten shifted muon versions, the entries that ITS OWN selection sends to mc_background and that
//          lie in the closed range of the measured muon (the rows that version 2 saved, so all can be compared) or may move
//          by its own true muon ("may_move"). "u" indexes the names in the object "lateral_names"
//   sig    of the files' entries 0, 100, 200, ... those that go to mc_signal_reco (after its deduplication): a control
//          against the saved rows. The deduplication sees the reconstructed tree only, not production's truth tree
// The exact rule (lower edges in, upper edges out) is applied later, from the saved values. No measured data are read.
#include "event/CVUniverse.h"
#include "event/MichelEvent.h"
#include "systematics/Systematics.h"
#include "cuts/MaxPzMu.h"
#include "cuts/MaxPtMu.h"
#include "PlotUtils/CrashOnROOTMessage.h"  // as production: a value that ROOT can't read ends the program; without it the old value would stay
#include "PlotUtils/ChainWrapper.h"
#include "PlotUtils/Cutter.h"
#include "PlotUtils/CCInclusiveCuts.h"
#include "PlotUtils/CCInclusiveSignal.h"
#include "PlotUtils/GeantHadronSystematics.h"
#include "PlotUtils/Model.h"
#include "PlotUtils/FluxAndCVReweighter.h"
#include "PlotUtils/GENIEReweighter.h"
#include "PlotUtils/LowRecoil2p2hReweighter.h"
#include "PlotUtils/MINOSEfficiencyReweighter.h"
#include "PlotUtils/RPAReweighter.h"
#include "Math/Vector4D.h"
#include "TFile.h"
#include "TH1.h"
#include "TNamed.h"
#include "TParameter.h"
#include "TTree.h"

#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <unordered_set>
#include <vector>

namespace {

typedef PlotUtils::Cutter<CVUniverse, MichelEvent> Cuts;
typedef PlotUtils::Model<CVUniverse, MichelEvent> Tune;

uint64_t eventKey(int run, int subrun, int nth)  // runEventLoopOmniFold.cpp, makeEventKey
{
  return (static_cast<uint64_t>(run) * 100000000ULL + static_cast<uint64_t>(subrun)) * 100000000ULL +
         static_cast<uint64_t>(nth);
}

std::string clean(const std::string& s)  // SanitizeForRootBranchName
{
  std::string out = s;
  for (char& c : out)
    if (!(std::isalnum(static_cast<unsigned char>(c)) || c == '_')) c = '_';
  return out;
}

struct Row
{
  long long entry = 0;
  int run = 0, subrun = 0, nth = 0, nu_pdg = 0, current = 0, n_cpi = 0;
  double reco[5] = {0}, w_reco = 0, truth[5] = {0}, w_truth = 0, theta_true = 0, vtx[3] = {0};

  void attach(TTree& t)
  {
    t.Branch("entry", &entry);
    t.Branch("mc_run", &run);
    t.Branch("mc_subrun", &subrun);
    t.Branch("mc_nthEvtInFile", &nth);
    const char* v[5] = {"pt", "pz", "eavail", "q3", "W"};  // GeV
    for (int j = 0; j < 5; ++j) t.Branch((std::string("reco_") + v[j]).c_str(), &reco[j]);
    for (int j = 0; j < 5; ++j) t.Branch((std::string("true_") + v[j]).c_str(), &truth[j]);
    t.Branch("w_reco", &w_reco);
    t.Branch("w_truth", &w_truth);
    t.Branch("theta_true", &theta_true);
    t.Branch("nu_pdg", &nu_pdg);
    t.Branch("current", &current);
    t.Branch("n_cpi", &n_cpi);  // true charged pions
    t.Branch("vtx_x", &vtx[0]);
    t.Branch("vtx_y", &vtx[1]);
    t.Branch("vtx_z", &vtx[2]);
  }

  // The universe is at the entry and has passed its selection. Leaves the reco mode set.
  void fill(CVUniverse& u, Tune& model, long long i, double wr)
  {
    MichelEvent evt;
    entry = i;
    CVUniverse::SetTruth(true);
    model.SetEntry(u, evt);
    w_truth = model.GetWeight(u, evt);
    truth[0] = u.GetMuonPTTrue();
    truth[1] = u.GetMuonPzTrue();
    truth[2] = u.GetEAvailableTrue() / 1000.0;
    truth[3] = u.Getq3True() / 1000.0;
    truth[4] = u.GetTrueExperimentersW() / 1000.0;
    theta_true = u.GetThetalepTrue();
    CVUniverse::SetTruth(false);
    w_reco = wr;
    reco[0] = u.GetMuonPT();
    reco[1] = u.GetMuonPz();
    reco[2] = u.NewEavail() / 1000.0;
    reco[3] = u.RecoQ3() / 1000.0;
    reco[4] = u.RecoW() / 1000.0;
    run = u.GetInt("mc_run");
    subrun = u.GetInt("mc_subrun");
    nth = u.GetInt("mc_nthEvtInFile");
    nu_pdg = u.GetTruthNuPDG();
    current = u.GetCurrent();
    n_cpi = u.GetNChargedPionsTrue();
    const ROOT::Math::XYZTVector v = u.GetTrueVertex();
    vtx[0] = v.X();
    vtx[1] = v.Y();
    vtx[2] = v.Z();
  }

  bool mayMove() const  // numu CC with the true muon in the closed range; the exact edges are applied later
  {
    return nu_pdg == 14 && current == 1 && truth[0] >= 0 && truth[0] <= 4.5 && truth[1] >= 1.5 && truth[1] <= 60;
  }
};

const char* const PARTS[10] = {"proton", "meson", "em", "other", "low_neutron", "mid_neutron", "high_neutron", "xtalk", "muon", "none"};
const char* const BLOBS[5] = {"p", "meson", "em", "other", "xtalk"};

struct Recoil  // what SpeciesResponseUniverse.h reads, unchanged
{
  double q0 = 0, part[10] = {0}, blob[5] = {0}, blob_all = 0, fuzz = 0;

  void attach(TTree& t)
  {
    t.Branch("q0", &q0);
    for (int j = 0; j < 10; ++j) t.Branch((std::string("part_") + PARTS[j]).c_str(), &part[j]);
    for (int j = 0; j < 5; ++j) t.Branch((std::string("blob_") + BLOBS[j]).c_str(), &blob[j]);
    t.Branch("blob_all", &blob_all);
    t.Branch("fuzz", &fuzz);
  }

  static double positive(const CVUniverse& u, const std::string& name)
  {
    const double v = u.GetDouble(name.c_str());
    return v > 0.0 ? v : 0.0;
  }

  void fill(const CVUniverse& u)
  {
    q0 = u.GetDouble((PlotUtils::MinervaUniverse::GetTreeName() + "_recoil_E").c_str());
    for (int j = 0; j < 10; ++j)
    {
      const std::string p = std::string("part_response_recoil_allNonMuonClusters_") + PARTS[j];
      part[j] = positive(u, p + "_id") + positive(u, p + "_od");
    }
    for (int j = 0; j < 5; ++j)
      blob[j] = positive(u, std::string("blob_recoil_E_tracker_") + BLOBS[j]) + positive(u, std::string("blob_recoil_E_ecal_") + BLOBS[j]);
    blob_all = u.GetDouble("blob_recoil_E_tracker") + u.GetDouble("blob_recoil_E_ecal");
    const std::vector<double> f = u.GetTrackerECALMuFuzz();
    fuzz = f[0] + f[1];
  }
};

double weightOf(CVUniverse& u, Tune& model, long long i, bool truthMode)  // the event loop's order of calls
{
  CVUniverse::SetTruth(truthMode);
  u.SetEntry(i);
  MichelEvent evt;
  model.SetEntry(u, evt);
  return model.GetWeight(u, evt);
}

bool selected(CVUniverse& u, Cuts& cuts)
{
  MichelEvent evt;
  return cuts.isMCSelected(u, evt, 1.0).all();
}

bool writeTree(TFile& out, TTree& t)
{
  out.cd();
  if (t.GetDirectory() != &out || out.WriteTObject(&t, t.GetName(), "Overwrite") <= 0)
  {
    std::cerr << "writing " << t.GetName() << " failed\n";
    return false;
  }
  return true;
}

}  // namespace

int main(int argc, char** argv)
{
  if (argc != 4 && argc != 5)
  {
    std::cerr << "usage: moved_dump PLAYLIST MANIFEST OUT.root [MAX_ENTRIES]\n";
    return 2;
  }
  TH1::AddDirectory(false);  // as production: no histogram of the library gets into the output file
  const std::string playlist(argv[1]), manifest(argv[2]), outPath(argv[3]);
  const long long maxEntries = argc == 5 ? std::atoll(argv[4]) : -1;
  if (argc == 5 && maxEntries <= 0) { std::cerr << "MAX_ENTRIES must be positive\n"; return 2; }

  std::vector<std::string> files;
  {
    std::ifstream in(manifest);
    if (!in) { std::cerr << "cannot read " << manifest << "\n"; return 3; }
    for (std::string p; in >> p;) files.push_back(p);
  }
  if (files.empty()) { std::cerr << "empty manifest\n"; return 3; }

  PlotUtils::MinervaUniverse::SetNuEConstraint(true);
  PlotUtils::MinervaUniverse::SetPlaylist("minervame" + playlist);
  PlotUtils::MinervaUniverse::SetAnalysisNuPDG(14);
  PlotUtils::MinervaUniverse::SetNFluxUniverses(100);
  PlotUtils::MinervaUniverse::SetZExpansionFaReweight(false);
  PlotUtils::MinervaUniverse::RPAMaterials(true);

  Cuts::reco_t sidebands, preCuts;
  Cuts::truth_t signalDefinition, phaseSpace;
  const double minZ = 5980, maxZ = 8422, apothem = 850;
  preCuts.emplace_back(new reco::ZRange<CVUniverse, MichelEvent>("Tracker", minZ, maxZ));
  preCuts.emplace_back(new reco::Apothem<CVUniverse, MichelEvent>(apothem));
  preCuts.emplace_back(new reco::MaxMuonAngle<CVUniverse, MichelEvent>(20.));
  preCuts.emplace_back(new reco::HasMINOSMatch<CVUniverse, MichelEvent>());
  preCuts.emplace_back(new reco::NoDeadtime<CVUniverse, MichelEvent>(1, "Deadtime"));
  preCuts.emplace_back(new reco::IsNeutrino<CVUniverse, MichelEvent>());
  signalDefinition.emplace_back(new truth::IsNeutrino<CVUniverse>());
  signalDefinition.emplace_back(new truth::IsCC<CVUniverse>());
  phaseSpace.emplace_back(new truth::ZRange<CVUniverse>("Tracker", minZ, maxZ));
  phaseSpace.emplace_back(new truth::Apothem<CVUniverse>(apothem));
  phaseSpace.emplace_back(new truth::MuonAngle<CVUniverse>(20.));
  phaseSpace.emplace_back(new truth::PZMuMin<CVUniverse>(1500.));
  phaseSpace.emplace_back(new MaxPzMu<CVUniverse>(60000.));
  phaseSpace.emplace_back(new MaxPtMu<CVUniverse>(4500.));
  Cuts cuts(std::move(preCuts), std::move(sidebands), std::move(signalDefinition), std::move(phaseSpace));

  std::vector<std::unique_ptr<PlotUtils::Reweighter<CVUniverse, MichelEvent>>> tune;
  tune.emplace_back(new PlotUtils::FluxAndCVReweighter<CVUniverse, MichelEvent>());
  tune.emplace_back(new PlotUtils::GENIEReweighter<CVUniverse, MichelEvent>(true, false));
  tune.emplace_back(new PlotUtils::LowRecoil2p2hReweighter<CVUniverse, MichelEvent>());
  tune.emplace_back(new PlotUtils::MINOSEfficiencyReweighter<CVUniverse, MichelEvent>());
  tune.emplace_back(new PlotUtils::RPAReweighter<CVUniverse, MichelEvent>());
  Tune model(std::move(tune));

  PlotUtils::ChainWrapper* chain = new PlotUtils::ChainWrapper("MasterAnaDev");
  for (const auto& f : files)
    if (chain->Add(f) <= 0) { std::cerr << "cannot add " << f << "\n"; return 4; }

  // the variations: weight-only ones, and the ones that shift the muon
  std::map<std::string, std::vector<CVUniverse*>> bands = GetStandardSystematics(chain);
  std::vector<std::pair<std::string, CVUniverse*>> vertical, lateral;
  size_t repeated = 0;  // Rvp1pi has the same weights as Rvn1pi; version 2 has no saved files of it (KNOWN_ISSUES, row 92)
  for (const auto& kv : bands)
  {
    if (kv.first == "cv") continue;
    if (kv.first == "Rvp1pi" || kv.first == "GENIE_Rvp1pi") { repeated += kv.second.size(); continue; }
    for (size_t k = 0; k < kv.second.size(); ++k)
      (kv.second[k]->IsVerticalOnly() ? vertical : lateral)
          .emplace_back(clean(kv.first) + "_" + std::to_string(k), kv.second[k]);
  }
  if (vertical.size() != 175 || lateral.size() != 10 || repeated != 2)
  {
    std::cerr << "expected 175 weight-only and 10 shifted versions and 2 of Rvp1pi, got " << vertical.size() << ", "
              << lateral.size() << " and " << repeated << "\n";
    return 4;
  }
  CVUniverse* cv = new CVUniverse(chain);

  if (std::ifstream(outPath)) { std::cerr << outPath << " exists\n"; return 5; }  // before ROOT, whose message would end the program without a word of ours
  TFile out(outPath.c_str(), "CREATE");  // never over an existing file
  if (out.IsZombie()) { std::cerr << "cannot create " << outPath << "\n"; return 5; }
  TTree tb("bkg", "central background rows with their truth"), tm("moved", "rows that may move: every variation"),
      tl("lat", "shifted muon versions: background rows"), ts("sig", "signal rows among every 100th entry");
  Row b, l, s;
  b.attach(tb);
  UChar_t may_move = 0;
  tb.Branch("may_move", &may_move);
  long long m_entry = 0;
  tm.Branch("entry", &m_entry);
  std::vector<double> vt(vertical.size()), vr(vertical.size());
  for (size_t k = 0; k < vertical.size(); ++k)
  {
    tm.Branch(("w_truth_" + vertical[k].first).c_str(), &vt[k]);
    tm.Branch(("w_reco_" + vertical[k].first).c_str(), &vr[k]);
  }
  Recoil recoil;
  recoil.attach(tm);
  int lu = 0;
  UChar_t l_move = 0;
  tl.Branch("u", &lu);
  tl.Branch("may_move", &l_move);
  l.attach(tl);
  s.attach(ts);

  std::unordered_set<uint64_t> seenSig;
  const long long all = chain->GetEntries();
  const long long n = maxEntries > 0 && maxEntries < all ? maxEntries : all;
  long long nSel = 0, nBkg = 0, nMove = 0, nSig = 0, nDup = 0, nLat = 0, nDisagree = 0;
  for (long long i = 0; i < n; ++i)
  {
    CVUniverse::SetTruth(true);
    cv->SetEntry(i);
    const bool sigT = cuts.isSignal(*cv, 1.0), psT = cuts.isEfficiencyDenom(*cv, 1.0);
    bool dup = false;
    if (sigT && psT)  // the signal loop's deduplication, over every phase-space entry, selected or not
      dup = !seenSig.insert(eventKey(cv->GetInt("mc_run"), cv->GetInt("mc_subrun"), cv->GetInt("mc_nthEvtInFile"))).second;

    CVUniverse::SetTruth(false);
    if (selected(*cv, cuts))
    {
      ++nSel;
      const bool toBkg = !(cuts.isSignal(*cv, 1.0) && cuts.isEfficiencyDenom(*cv, 1.0));
      nDisagree += toBkg == (sigT && psT);
      if (toBkg)
      {
        b.fill(*cv, model, i, weightOf(*cv, model, i, false));
        may_move = b.mayMove();
        tb.Fill();
        ++nBkg;
        if (may_move)
        {
          m_entry = i;
          for (size_t k = 0; k < vertical.size(); ++k)
          {
            vt[k] = weightOf(*vertical[k].second, model, i, true);
            vr[k] = weightOf(*vertical[k].second, model, i, false);
          }
          CVUniverse::SetTruth(false);
          cv->SetEntry(i);
          recoil.fill(*cv);
          tm.Fill();
          ++nMove;
        }
      }
      else
      {
        ++nSig;
        nDup += dup;
        if (i % 100 == 0 && !dup)
        {
          s.fill(*cv, model, i, weightOf(*cv, model, i, false));
          ts.Fill();
        }
      }
    }

    // each shifted version selects its own entries
    for (size_t k = 0; k < lateral.size(); ++k)
    {
      CVUniverse& u = *lateral[k].second;
      CVUniverse::SetTruth(false);
      u.SetEntry(i);
      if ((cuts.isSignal(u, 1.0) && cuts.isEfficiencyDenom(u, 1.0)) || !selected(u, cuts)) continue;
      const double pt = u.GetMuonPT(), pz = u.GetMuonPz();  // the saved files keep the closed window of the measured muon
      l.fill(u, model, i, weightOf(u, model, i, false));
      l_move = l.mayMove();
      if (!l_move && !(pt >= 0 && pt <= 4.5 && pz >= 1.5 && pz <= 60)) continue;
      lu = static_cast<int>(k);
      tl.Fill();
      ++nLat;
    }
  }

  std::string names;
  for (const auto& p : lateral) names += (names.empty() ? "" : ",") + p.first;
  out.cd();
  TNamed nLatNames("lateral_names", names.c_str()), nPion("eavail_mass_pion_MeV", "139.57"), nPl("playlist", playlist.c_str());
  TParameter<long long> pAll("n_entries", all), pRead("n_read", n);
  if (out.WriteTObject(&nLatNames) <= 0 || out.WriteTObject(&nPion) <= 0 || out.WriteTObject(&nPl) <= 0 ||
      out.WriteTObject(&pAll) <= 0 || out.WriteTObject(&pRead) <= 0)
  {
    std::cerr << "writing the names failed\n";
    return 6;
  }
  if (!writeTree(out, tb) || !writeTree(out, tm) || !writeTree(out, tl) || !writeTree(out, ts)) return 6;
  const long long nS = ts.GetEntries();
  out.Close();

  TFile check(outPath.c_str(), "READ");
  const std::pair<const char*, long long> want[4] = {{"bkg", nBkg}, {"moved", nMove}, {"lat", nLat}, {"sig", nS}};
  for (const auto& w : want)
  {
    TTree* back = check.IsZombie() ? nullptr : dynamic_cast<TTree*>(check.Get(w.first));
    if (!back || back->GetEntries() != w.second) { std::cerr << w.first << " does not read back\n"; return 7; }
  }
  if (nDisagree) { std::cerr << nDisagree << " entries are routed differently in the two modes\n"; return 8; }
  std::cout << "moved_dump " << playlist << " entries " << all << " read " << n << " selected " << nSel << " bkg " << nBkg
            << " may_move " << nMove << " sig " << nSig << " dup " << nDup << " lat " << nLat << " sig_sample " << nS << "\n";
  return 0;
}
