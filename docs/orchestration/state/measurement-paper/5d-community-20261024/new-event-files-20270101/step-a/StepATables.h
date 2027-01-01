// StepATables: every row of the event files with what version 2's selection sees, cut by cut (steps 0 and A of the rerun on MINERvA's new event files).
// Names, units, and groups: hub/new-event-files-20270101/STEP-A-PARTS.md and STEP-A-CONVENTIONS.md. tables.py turns the output into one .npz per event file.
//
// Nothing is calculated anew here: cuts, weights, and quantities are the calls that runEventLoopOmniFold.cpp makes itself, in the same state (truth or reco mode).
// Exceptions, because version 2 has no function for them: the volume cut with each of the two vertices, and the energies that are read straight from the file.
// No row is left out, no doubled event is merged, and a value that isn't a number stays as it is.
#ifndef STEPATABLES_H
#define STEPATABLES_H

#include <cmath>
#include <iostream>
#include <limits>
#include <string>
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

struct Where {                // which file a row of the chain belongs to
  std::vector<Long64_t> first;
  std::vector<std::string> names;
  template <class Chain> explicit Where(Chain* c) {
    c->GetEntries();
    TChain* t = c->GetChain();
    for (int i = 0; i <= t->GetNtrees(); ++i) first.push_back(t->GetTreeOffset()[i]);
    for (int i = 0; i < t->GetNtrees(); ++i) names.push_back(t->GetListOfFiles()->At(i)->GetTitle());
  }
  int file = 0;
  int Of(Long64_t row) { while (row >= first[file + 1]) ++file; return file; }
  Long64_t Rows() const { return first.back(); }
};

struct Row {
  int file; Long64_t run, subrun, event, slice;
  double vtx[3], ann[3], mu_pt, mu_pz, mu_theta, recoil, tracker, ecal, hcal, nucl, od, fuzz_tracker, fuzz_ecal, eavail, q3, w_had, w, w_minos;
  Bool_t selected, minos_match, in_vol_vtx, in_vol_ann, cut[kCuts];

  void Attach(TTree* t, bool mc) {
    t->Branch("file", &file, "file/I");
    for (auto& c : std::vector<std::pair<const char*, Long64_t*>>{{"run", &run}, {"subrun", &subrun}, {"event", &event}, {"slice", &slice}}) t->Branch(c.first, c.second, (std::string(c.first) + "/L").c_str());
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
    TTree* meta = f && !f->IsZombie() ? (TTree*)f->Get("Meta") : nullptr;
    TLeaf* leaf = meta ? meta->GetLeaf("POT_Used") : nullptr;
    if (!leaf || meta->GetEntries() < 1) { std::cerr << "STEP A: no POT_Used in " << source << "\n"; read = false; }
    else for (Long64_t k = 0; k < meta->GetEntries(); ++k) { leaf->GetBranch()->GetEntry(k); pot += leaf->GetValue(); }
    delete f;
    n.Fill();
  }
  out->cd();
  const bool ok = read && whole && t->Write() > 0 && n.Write() > 0;
  std::cout << "STEP A: table " << name << (ok ? " written" : " FAILED") << "\n";
  return ok;
}

template <class Universe, class Event, class Chain, class Cutter, class Cut, class Model, class Reweighter>
int Run(Chain* truth, Universe* truthCV, Chain* reco, Universe* recoCV, Chain* data, Universe* dataCV, Cutter& cutter, const std::vector<Cut*>& cuts, Model& model,
        const Reweighter* minos, double minZ, double maxZ, double apothem, const char* to) {
  if (cuts.size() != kCuts) { std::cerr << "STEP A: " << cuts.size() << " cuts, not " << kCuts << "\n"; return 1; }
  TFile* out = TFile::Open(to, "CREATE");
  if (!out || out->IsZombie()) { std::cerr << "STEP A: cannot write " << to << "\n"; return 1; }
  bool ok = true;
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
      Universe::SetTruth(true);
      Event e;
      truthCV->SetEntry(i);
      model.SetEntry(*truthCV, e);
      w_truth = model.GetWeight(*truthCV, e);                    // truth mode: the MINOS efficiency counts as 1 there
      run = truthCV->GetInt("mc_run"); subrun = truthCV->GetInt("mc_subrun"); event = truthCV->GetInt("mc_nthEvtInFile");
      is_signal = cutter.isEfficiencyDenom(*truthCV, w_truth);
      pt = truthCV->GetMuonPTTrue(); pz = truthCV->GetMuonPzTrue();
      eavail = truthCV->GetEAvailableTrue() / 1000.0; q3 = truthCV->Getq3True() / 1000.0; w = truthCV->GetTrueExperimentersW() / 1000.0;
      t->Fill();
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
      Universe::SetTruth(false);
      Event e;
      u->SetEntry(i);
      if (mc) {
        model.SetEntry(*u, e);
        r.w = model.GetWeight(*u, e);
        r.w_minos = minos->GetWeight(*u, e);
        r.run = u->GetInt("mc_run"); r.subrun = u->GetInt("mc_subrun"); r.event = u->GetInt("mc_nthEvtInFile");
      } else { r.run = u->GetInt("ev_run"); r.subrun = u->GetInt("ev_subrun"); r.event = u->GetInt("ev_gate"); }
      Fill(*u, e, cuts, minZ, maxZ, apothem, r);
      r.selected = mc ? cutter.isMCSelected(*u, e, r.w).all() : cutter.isDataSelected(*u, e).all();
      t->Fill();
    }
    ok = Done(out, t, name, where) && ok;
  }
  out->Close();
  return ok && !out->IsZombie() ? 0 : 1;
}

}  // namespace stepa

#endif  // STEPATABLES_H
