// nuwro_particles.C -- NuWro's outgoing particles in the form of GENIE's gst tree, for hp_gen.py. Same event loop and same
// particle list (e->post) as nuwro_to_flat_5d.C; nothing is selected or left out. Run in the NuWro UPS env:
//   root -l -b -q 'nuwro_particles.C("nuwro_p1.root","nuwro_particles_p1.root")'
// tgt is 0: these events are on carbon, and hp_gen.py only looks for hydrogen.
#include "event1.h"
void nuwro_particles(const char* fin, const char* fout) {
  gSystem->Load(Form("%s/bin/event1.so", gSystem->Getenv("NUWRO_FQ_DIR")));
  TFile in(fin);
  TTree* t = (TTree*)in.Get("treeout");
  event* e = new event();
  t->SetBranchAddress("e", &e);
  TFile out(fout, "CREATE");
  if (out.IsZombie()) { printf("refusing: %s exists\n", fout); gSystem->Exit(2); }
  TTree* o = new TTree("nuwro_particles", "NuWro particles");
  const int MAX = 1000;
  int cc, nf, tgt, pdgf[MAX]; double pxl, pyl, pzl, Ef[MAX], pxf[MAX], pyf[MAX], pzf[MAX];
  o->Branch("cc", &cc, "cc/I"); o->Branch("tgt", &tgt, "tgt/I");
  o->Branch("pxl", &pxl, "pxl/D"); o->Branch("pyl", &pyl, "pyl/D"); o->Branch("pzl", &pzl, "pzl/D");
  o->Branch("nf", &nf, "nf/I"); o->Branch("pdgf", pdgf, "pdgf[nf]/I"); o->Branch("Ef", Ef, "Ef[nf]/D");
  o->Branch("pxf", pxf, "pxf[nf]/D"); o->Branch("pyf", pyf, "pyf[nf]/D"); o->Branch("pzf", pzf, "pzf[nf]/D");
  const Long64_t N = t->GetEntries();
  for (Long64_t i = 0; i < N; i++) {
    t->GetEntry(i);
    cc = e->flag.cc ? 1 : 0;
    tgt = 0;
    pxl = pyl = 0; pzl = -9999; nf = 0;
    if (e->post.size() > (unsigned)MAX) { printf("refusing: event %lld has %zu particles\n", i, e->post.size()); gSystem->Exit(2); }
    for (unsigned k = 0; k < e->post.size(); k++) {
      particle& p = e->post[k];
      if (p.pdg == 13 || p.pdg == -13) { pxl = p.x / 1000.0; pyl = p.y / 1000.0; pzl = p.z / 1000.0; }  // the last muon, as there
      pdgf[nf] = p.pdg; Ef[nf] = p.t / 1000.0; pxf[nf] = p.x / 1000.0; pyf[nf] = p.y / 1000.0; pzf[nf] = p.z / 1000.0; nf++;
    }
    o->Fill();
  }
  o->Write(); out.Close();
  printf("nuwro_particles: wrote %s with %lld events\n", fout, N);
}
