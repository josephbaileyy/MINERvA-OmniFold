R__LOAD_LIBRARY(puproj/puproj.so)
#include "puproj/puprojProjectHeaders.h"
// dump(in, out): edges, CV, and every vertical band's universes (with fUnivWgts) as text
void dump(const char* in, const char* out){
  TFile f(in); auto h=(PlotUtils::MnvH1D*)f.Get("flux_E_cvweighted");
  if(!h){ printf("NOHIST\n"); gSystem->Exit(3);}
  FILE* o=fopen(out,"w"); int n=h->GetNbinsX();
  fprintf(o,"edges"); for(int b=1;b<=n+1;b++) fprintf(o," %.17g",h->GetXaxis()->GetBinLowEdge(b)); fprintf(o,"\n");
  fprintf(o,"cv"); for(int b=1;b<=n;b++) fprintf(o," %.17g",h->GetBinContent(b)); fprintf(o,"\n");
  for(auto& kv: h->fVertErrorBandMap){ auto eb=kv.second;
    fprintf(o,"band %s %zu\n",kv.first.c_str(),eb->fHists.size());
    fprintf(o,"wgts"); for(double w: eb->fUnivWgts) fprintf(o," %.17g",w); fprintf(o,"\n");
    for(size_t u=0;u<eb->fHists.size();u++){ fprintf(o,"u %zu",u); for(int b=1;b<=n;b++) fprintf(o," %.17g",eb->fHists[u]->GetBinContent(b)); fprintf(o,"\n"); } }
  fclose(o); printf("OK nbins=%d bands=%zu\n",n,h->fVertErrorBandMap.size());
}
