// The repaired StepATables.h on real event files: its Where and Look at the first row of each file, then every column it names, read in the library's order.  real_files data|mc FILE...
// First the order before the repair: is the first column found in the file that is open after counting? Names and yes or no; no count, no value.
#include "StepATables.h"
struct Chain { TChain t; Chain(const char* n) : t(n) {} Long64_t GetEntries() { return t.GetEntries(); } TChain* GetChain() { return &t; } };
static bool pass(Chain& c, const stepa::Columns& a, const stepa::Columns& b) {
  stepa::Where w(&c); int files = 0;
  for (size_t f = 0; f + 1 < w.first.size(); ++f) {
    if (w.first[f] == w.first[f + 1]) { std::cout << "  file " << f + 1 << ": no rows, nothing asked\n"; continue; }
    w.Of(w.first[f]); w.Look(w.first[f], a, b); ++files;
    for (Long64_t i : {w.first[f], w.first[f + 1] - 1}) for (auto* s : {&a, &b}) for (auto& x : *s) {      // first and last row
      const Long64_t k = c.t.LoadTree(i); TLeaf* l = k < 0 ? nullptr : c.t.GetLeaf(x.first);
      if (!l || (l->GetLeafCount() && l->GetLeafCount()->GetBranch()->GetEntry(k) <= 0) || l->GetBranch()->GetEntry(k) < 0) { std::cout << "  NOT READ " << x.first << "\n"; return false; }
    }
    std::cout << "  file " << f + 1 << ": columns there, right types, first and last row read\n";
  }
  return files > 0;
}
int main(int n, char** v) {
  const bool mc = std::string(v[1]) == "mc"; bool ok = true;
  for (const char* tree : {"MasterAnaDev", "Truth"}) {
    if (!mc && std::string(tree) == "Truth") continue;
    const bool truth = std::string(tree) == "Truth"; std::cout << tree << "\n";
    Chain c(tree); for (int i = 2; i < n; ++i) c.t.Add(v[i]);
    c.GetEntries(); const auto& a = mc ? stepa::kTrue : stepa::kData; const stepa::Columns none;
    std::cout << "  before the repair: " << a[0].first << (c.t.GetTree() && c.t.GetTree()->GetLeaf(a[0].first) ? " found" : " NOT FOUND") << " in the file that is open after counting\n";
    for (auto& x : a) if (!c.t.GetTree() || !c.t.GetTree()->GetLeaf(x.first)) std::cout << "    it lacks " << x.first << "\n";
    ok &= pass(c, a, truth ? none : stepa::kReco);
  }
  std::cout << (ok ? "PASS" : "FAIL") << "\n"; return !ok;
}
