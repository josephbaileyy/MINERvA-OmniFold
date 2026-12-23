"""C4's fit (mlp_refine.py's network, loss and optimiser) on pen.py's made-up points, for the declared number of steps."""
import sys, time, re
import numpy as np, torch
src = open("pen.py").read().split("def newton")[0].split("def objective")[0].replace("import spl_refine as S, srff_refine as R\n", "").replace("from scipy.optimize import minimize\n", "")
hid, width, wd, steps = int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5]), 16060   # 20 epochs of 3,289,238 rows in batches of 4,096
exec(src)
import mlp_refine as M
torch.set_num_threads(1); torch.manual_seed(2042)
net = M._build_mlp(5, hid, width, "cpu"); opt = torch.optim.AdamW(net.parameters(), lr=1e-3, betas=(0.9, 0.999), eps=1e-8, weight_decay=wd, foreach=False)
Z = torch.tensor((x - x.mean(0)) / x.std(0)); X2 = torch.cat([Z, Z]); Y = torch.cat([torch.ones(n), torch.zeros(n)]).double(); V = torch.tensor(np.concatenate([vd, vb]))
gen = torch.Generator().manual_seed(2042); t = time.time(); k = 0
def bias():
    with torch.no_grad(): g = np.clip(torch.sigmoid(net(Z).squeeze(-1)).numpy(), 1e-6, 1 - 1e-6)
    r = np.abs(np.bincount(cell, (d + b) * np.maximum(0, 2 * g - 1), 42) / np.bincount(cell, true, 42) - 1) * 100
    return f"median {np.median(r):.3f}% largest {r.max():.3f}%"
while k < steps:
    p = torch.randperm(2 * n, generator=gen)
    for s in range(0, 2 * n, 4096):
        i = p[s:s + 4096]; opt.zero_grad(); M._minibatch_loss(net(X2[i]).squeeze(-1), Y[i], V[i]).backward(); opt.step(); k += 1
        if k in (4000, 8000, steps): print(f"steep {steep} {hid}x{width} wd {wd:g} step {k}: {bias()} ({time.time()-t:.0f} s)", flush=True)
        if k == steps: break
