// StepATables: every row of the event files with what version 2's selection sees, cut by cut (steps 0 and A of the rerun on MINERvA's new event files).
// Names, units, and groups: hub/new-event-files-20270101/STEP-A-COUNTING-4.md, section 1. tables.py turns the output into one .npz per event file.
//
// Nothing is calculated anew here: cuts, weights, and quantities are the calls that runEventLoopOmniFold.cpp makes itself, in the same state (truth or reco mode).
// Exceptions, because version 2 has no function for them: the volume cut with each of the two vertices, and the energies that are read straight from the file.
// "use" says what version 2 does with a row: its signal loop and its background loop, asked in their order, with their calls and its own event key.
// No row is left out, no doubled event is merged, and a value that isn't a number stays as it is.
#ifndef STEPATABLES_H
#define STEPATABLES_H

#include <dirent.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

#include "TFile.h"
#include "TTree.h"
#include "TChain.h"
#include "TLeaf.h"

namespace stepa {

constexpr int kCuts = 6;      // version 2's cuts in their order; the patch takes the very objects that version 2's Cutter uses
constexpr const char* kCutNames[kCuts] = {"tracker_z", "apothem", "muon_angle", "minos_match", "deadtime", "muon_charge"};

// version 2's volume cut (reco::ZRange and reco::Apothem) for any vertex; false if a coordinate isn't a number
inline bool InVolume(double x, double y, double z, double minZ, double maxZ, double apothem) {
  return z >= minZ && z <= maxZ && std::fabs(y) < -1. / std::sqrt(3.) * std::fabs(x) + 2. * apothem / std::sqrt(3.) && std::fabs(x) < apothem;
}

// Every open descriptor of this file must have O_NOATIME, whatever way ROOT opened it, if the file is one of ours (below $STEPA_NOATIME). At least one must be open.
inline bool Quiet(const std::string& source) {
  const char* top = std::getenv("STEPA_NOATIME");
  if (!top || !*top || source.compare(0, std::string(top).size(), top) != 0) return true;
  struct stat want, have;
  int seen = 0, loud = 0;
  DIR* d = stat(source.c_str(), &want) == 0 ? opendir("/proc/self/fd") : nullptr;
  if (d) {
    while (const dirent* e = readdir(d)) {
      const int fd = std::atoi(e->d_name);
      if (e->d_name[0] == '.' || fstat(fd, &have) != 0 || have.st_dev != want.st_dev || have.st_ino != want.st_ino) continue;
      ++seen;
      if (!(fcntl(fd, F_GETFL) & O_NOATIME)) ++loud;
    }
    closedir(d);
  }
  if (seen && !loud) return true;
  std::cerr << "STEP A: " << source << (seen ? " is open without O_NOATIME\n" : " isn't among the open files\n");
  return false;
}

using Columns = std::vector<std::pair<const char*, const char*>>;   // name and type of the columns that this file asks for by itself
const Columns kTrue{{"mc_run", "Int_t"}, {"mc_subrun", "Int_t"}, {"mc_nthEvtInFile", "Int_t"}};
const Columns kData{{"ev_run", "Int_t"}, {"ev_subrun", "Int_t"}, {"ev_gate", "Int_t"}};
const Columns kReco{{"n_slices", "Int_t"}, {"slice_numbers", "Int_t"}, {"vtx", "Double_t"}, {"ANN_vtx", "Double_t"}, {"MasterAnaDev_recoil_E", "Double_t"}, {"blob_recoil_E_tracker", "Double_t"},
  {"blob_recoil_E_ecal", "Double_t"}, {"blob_recoil_E_hcal", "Double_t"}, {"blob_recoil_E_nucl", "Double_t"}, {"blob_recoil_E_od", "Double_t"}};

struct Where {                // which file a row of the chain belongs to
  TChain* chain;
  std::vector<Long64_t> first;
  std::vector<std::string> names;
  template <class Chain> explicit Where(Chain* c) {
    c->GetEntries();
    TChain* t = chain = c->GetChain();
    for (int i = 0; i <= t->GetNtrees(); ++i) first.push_back(t->GetTreeOffset()[i]);
    for (int i = 0; i < t->GetNtrees(); ++i) names.push_back(t->GetListOfFiles()->At(i)->GetTitle());
  }
  int file = 0;
  int Of(Long64_t row) { while (row >= first[file + 1]) ++file; return file; }
  Long64_t Rows() const { return first.back(); }
  // Before the first row of a file is used: its columns are there, with their types. At a change of file MINERvA's library only prints
  // "Can't find branch" when one is missing, and goes on with what it had from the file before.
  // Loading the row here, before anybody asks for a column, matters for the first row too: the library looks a new column up in the file that is open,
  // and after counting that is the chain's LAST file, which can be one without rows that lacks columns.
  void Look(Long64_t row, const Columns& a, const Columns& b) const {
    TTree* t = chain->LoadTree(row) == 0 ? chain->GetTree() : nullptr;
    for (const Columns* some : {&a, &b}) for (const auto& c : *some) {
      TLeaf* l = t ? t->GetLeaf(c.first) : nullptr;
      if (l && std::string(l->GetTypeName()) == c.second) continue;
      std::cerr << "STEP A: " << names[file] << " : column " << c.first << (l ? " has the type " : " is missing") << (l ? l->GetTypeName() : "") << "\n";
      std::exit(1);
    }
  }
};

struct Row {
  int file; Long64_t run, subrun, event, slice, use;
  double vtx[3], ann[3], mu_pt, mu_pz, mu_theta, recoil, tracker, ecal, hcal, nucl, od, fuzz_tracker, fuzz_ecal, eavail, q3, w_had, w, w_minos;
  Bool_t selected, minos_match, in_vol_vtx, in_vol_ann, cut[kCuts];

  void Attach(TTree* t, bool mc) {
    t->Branch("file", &file, "file/I");
    for (auto& c : std::vector<std::pair<const char*, Long64_t*>>{{"run", &run}, {"subrun", &subrun}, {"event", &event}, {"slice", &slice}, {"use", &use}}) t->Branch(c.first, c.second, (std::string(c.first) + "/L").c_str());
    std::vector<std::pair<std::string, double*>> d{{"vtx_x", vtx}, {"vtx_y", vtx + 1}, {"vtx_z", vtx + 2}, {"ann_x", ann}, {"ann_y", ann + 1}, {"ann_z", ann + 2}, {"mu_pt", &mu_pt}, {"mu_pz", &mu_pz},
      {"mu_theta", &mu_theta}, {"recoil", &recoil}, {"recoil_tracker", &tracker}, {"recoil_ecal", &ecal}, {"recoil_hcal", &hcal}, {"recoil_nucl", &nucl}, {"recoil_od", &od},
      {"recoil_fuzz_tracker", &fuzz_tracker}, {"recoil_fuzz_ecal", &fuzz_ecal}, {"eavail", &eavail}, {"q3", &q3}, {"w_had", &w_had}};
    if (mc) { d.push_back({"w", &w}); d.push_back({"w_minos", &w_minos}); }
    for (auto& c : d) t->Branch(c.first.c_str(), c.second, (c.first + "/D").c_str());
    t->Branch("selected", &selected, "selected/O");
    t->Branch("minos_match", &minos_match, "minos_match/O");
    t->Branch("in_vol_vtx", &in_vol_vtx, "in_vol_vtx/O");
    t->Branch("in_vol_ann", &in_vol_ann, "in_vol_ann/O");
    for (int i = 0; i < kCuts; ++i) t->Branch((std::string("cut_") + kCutNames[i]).c_str(), cut + i, (std::string("cut_") + kCutNames[i] + "/O").c_str());
  }
};

inline void Three(const std::vector<double>& v, double* to) { for (int k = 0; k < 3; ++k) to[k] = k < (int)v.size() ? v[k] : std::numeric_limits<double>::quiet_NaN(); }

// What data and simulation have in common; reco mode.
template <class Universe, class Event, class Cut>
void Fill(const Universe& u, Event& e, const std::vector<Cut*>& cuts, double minZ, double maxZ, double apothem, Row& r) {
  r.slice = u.GetInt("n_slices") > 0 ? u.GetVecElemInt("slice_numbers", 0) : -1;
  Three(u.GetVecDouble("vtx"), r.vtx);
  Three(u.GetVecDouble("ANN_vtx"), r.ann);
  r.in_vol_vtx = InVolume(r.vtx[0], r.vtx[1], r.vtx[2], minZ, maxZ, apothem);
  r.in_vol_ann = InVolume(r.ann[0], r.ann[1], r.ann[2], minZ, maxZ, apothem);
  r.mu_pt = u.GetMuonPT();
  r.mu_pz = u.GetMuonPz();
  r.mu_theta = u.GetThetamu();
  r.minos_match = u.IsMinosMatchMuon();
  r.recoil = u.GetDouble("MasterAnaDev_recoil_E") / 1000.0;      // MeV -> GeV, here and below; the energy transfer of version 2's q3 and W
  r.tracker = u.GetDouble("blob_recoil_E_tracker") / 1000.0;
  r.ecal = u.GetDouble("blob_recoil_E_ecal") / 1000.0;
  r.hcal = u.GetDouble("blob_recoil_E_hcal") / 1000.0;
  r.nucl = u.GetDouble("blob_recoil_E_nucl") / 1000.0;
  r.od = u.GetDouble("blob_recoil_E_od") / 1000.0;
  const std::vector<double> fuzz = u.GetTrackerECALMuFuzz();     // the muon's extra energy, which version 2 takes off E_avail
  r.fuzz_tracker = fuzz[0] / 1000.0;
  r.fuzz_ecal = fuzz[1] / 1000.0;
  r.eavail = u.NewEavail() / 1000.0;
  r.q3 = u.RecoQ3() / 1000.0;
  r.w_had = u.RecoW() / 1000.0;
  for (int i = 0; i < kCuts; ++i) r.cut[i] = cuts[i]->passesCut(u, e);
}

// rows that were written against rows of each file, and where the files begin
inline bool Done(TFile* out, TTree* t, const char* name, const Where& w) {
  out->cd();
  const bool whole = t->GetEntries() == w.Rows();
  TTree n((std::string(name) + "_files").c_str(), "");
  Long64_t rows = 0;
  double pot = 0;
  std::string source;
  n.Branch("rows", &rows, "rows/L");
  n.Branch("pot", &pot, "pot/D");                                // POT_Used of the file, added up as MINERvA's library does for a whole list
  n.Branch("source", &source);
  bool read = true;
  for (size_t i = 0; i < w.names.size(); ++i) {
    rows = w.first[i + 1] - w.first[i];
    source = w.names[i];
    pot = 0;
    TFile* f = TFile::Open(source.c_str());
    if (f && !Quiet(source)) read = false;
    if (f && !f->IsZombie() && !f->Get(w.chain->GetName())) { std::cerr << "STEP A: no tree " << w.chain->GetName() << " in " << source << "\n"; read = false; }      // a chain takes it for a file without rows
    TTree* meta = f && !f->IsZombie() ? (TTree*)f->Get("Meta") : nullptr;
    TLeaf* leaf = meta ? meta->GetLeaf("POT_Used") : nullptr;
    if (!leaf || meta->GetEntries() < 1) { std::cerr << "STEP A: no POT_Used in " << source << "\n"; read = false; }
    else for (Long64_t k = 0; k < meta->GetEntries(); ++k) {
      if (leaf->GetBranch()->GetEntry(k) <= 0 || !std::isfinite(leaf->GetValue())) { std::cerr << "STEP A: POT_Used can't be read in " << source << "\n"; read = false; break; }
      pot += leaf->GetValue();                                   // a failed read would leave the last entry's value here
    }
    delete f;
    if (n.Fill() <= 0) read = false;
  }
  out->cd();
  const bool ok = read && whole && t->Write() > 0 && n.Write() > 0 && !out->TestBit(TFile::kWriteError);
  std::cout << "STEP A: table " << name << (ok ? " written" : " FAILED") << "\n";
  return ok;
}

template <class Universe, class Event, class Chain, class Cutter, class Cut, class Model, class Reweighter, class Key>
int Run(Chain* truth, Universe* truthCV, Chain* reco, Universe* recoCV, Chain* data, Universe* dataCV, Cutter& cutter, const std::vector<Cut*>& cuts, Model& model,
        const Reweighter* minos, double minZ, double maxZ, double apothem, Key key, const char* to) {
  if (cuts.size() != kCuts) { std::cerr << "STEP A: " << cuts.size() << " cuts, not " << kCuts << "\n"; return 1; }
  TFile* out = TFile::Open(to, "CREATE");
  if (!out || out->IsZombie()) { std::cerr << "STEP A: cannot write " << to << "\n"; return 1; }
  bool ok = true;
  std::unordered_set<uint64_t> known, seen;                      // version 2's truthDenomIDs and seenRecoKeys
  {   // every true event
    out->cd();
    TTree* t = new TTree("ref", "");
    int file; Long64_t run, subrun, event; Bool_t is_signal; double pt, pz, eavail, q3, w, w_truth;
    t->Branch("file", &file, "file/I"); t->Branch("run", &run, "run/L"); t->Branch("subrun", &subrun, "subrun/L"); t->Branch("event", &event, "event/L");
    t->Branch("is_signal", &is_signal, "is_signal/O");
    t->Branch("true_pt", &pt, "true_pt/D"); t->Branch("true_pz", &pz, "true_pz/D"); t->Branch("true_eavail", &eavail, "true_eavail/D"); t->Branch("true_q3", &q3, "true_q3/D"); t->Branch("true_w", &w, "true_w/D");
    t->Branch("w_truth", &w_truth, "w_truth/D");
    Where where(truth);
    for (Long64_t i = 0; i < where.Rows(); ++i) {
      file = where.Of(i);
      const bool first = i == where.first[file];
      if (first) where.Look(i, kTrue, {});
      Universe::SetTruth(true);
      Event e;
      truthCV->SetEntry(i);
      model.SetEntry(*truthCV, e);
      w_truth = model.GetWeight(*truthCV, e);                    // truth mode: the MINOS efficiency counts as 1 there
      run = truthCV->GetInt("mc_run"); subrun = truthCV->GetInt("mc_subrun"); event = truthCV->GetInt("mc_nthEvtInFile");
      is_signal = cutter.isEfficiencyDenom(*truthCV, w_truth);
      if (is_signal) known.insert(key(run, subrun, event));
      pt = truthCV->GetMuonPTTrue(); pz = truthCV->GetMuonPzTrue();
      eavail = truthCV->GetEAvailableTrue() / 1000.0; q3 = truthCV->Getq3True() / 1000.0; w = truthCV->GetTrueExperimentersW() / 1000.0;
      if (t->Fill() <= 0 || (first && !Quiet(where.names[file]))) ok = false;
    }
    ok = Done(out, t, "ref", where) && ok;
  }
  for (const bool mc : {true, false}) {   // every reconstructed event, before any cut
    out->cd();
    const char* name = mc ? "rec_mc" : "rec_data";
    TTree* t = new TTree(name, "");
    Row r;
    r.Attach(t, mc);
    Chain* c = mc ? reco : data;
    Universe* u = mc ? recoCV : dataCV;
    Where where(c);
    for (Long64_t i = 0; i < where.Rows(); ++i) {
      r.file = where.Of(i);
      const bool first = i == where.first[r.file];
      if (first) where.Look(i, mc ? kTrue : kData, kReco);
      Universe::SetTruth(false);
      Event e;
      u->SetEntry(i);
      bool signal = false;
      if (mc) {
        model.SetEntry(*u, e);
        r.w = model.GetWeight(*u, e);
        r.w_minos = minos->GetWeight(*u, e);
        Universe::SetTruth(true);                                // the signal loop asks for the weight and the signal in truth mode
        const double wt = model.GetWeight(*u, e);
        signal = cutter.isSignal(*u, wt) && cutter.isEfficiencyDenom(*u, wt);
        Universe::SetTruth(false);
        r.run = u->GetInt("mc_run"); r.subrun = u->GetInt("mc_subrun"); r.event = u->GetInt("mc_nthEvtInFile");
      } else { r.run = u->GetInt("ev_run"); r.subrun = u->GetInt("ev_subrun"); r.event = u->GetInt("ev_gate"); }
      Fill(*u, e, cuts, minZ, maxZ, apothem, r);
      r.selected = mc ? cutter.isMCSelected(*u, e, r.w).all() : cutter.isDataSelected(*u, e).all();
      r.use = r.selected;
      if (mc) {
        const bool agrees = signal && known.count(key(r.run, r.subrun, r.event)), again = agrees && !seen.insert(key(r.run, r.subrun, r.event)).second;
        const bool background = r.selected && !(cutter.isSignal(*u, r.w) && cutter.isEfficiencyDenom(*u, r.w));     // the background loop asks in reco mode
        if (r.selected && background == signal) { if (ok) std::cerr << "STEP A: a row that is both signal and background, or neither\n"; ok = false; }
        if (r.selected) r.use = background ? 2 : !agrees ? 3 : again ? 4 : 1;
      }
      if (t->Fill() <= 0 || (first && !Quiet(where.names[r.file]))) ok = false;
    }
    ok = Done(out, t, name, where) && ok;
  }
  out->Close();
  return ok && !out->IsZombie() && !out->TestBit(TFile::kWriteError) ? 0 : 1;
}

}  // namespace stepa

#endif  // STEPATABLES_H
