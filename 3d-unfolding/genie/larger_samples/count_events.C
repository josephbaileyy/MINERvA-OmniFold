// The number of entries in a tree, for the measuring job:  root -l -b -q 'count_events.C("flat.root","gst")'  prints "entries <n>" (-1: no such file or tree)
void count_events(const char* file, const char* tree) {
  TFile* f = TFile::Open(file);
  TTree* t = (f && !f->IsZombie()) ? (TTree*)f->Get(tree) : 0;
  printf("entries %lld\n", t ? (Long64_t)t->GetEntries() : (Long64_t)-1);
}
