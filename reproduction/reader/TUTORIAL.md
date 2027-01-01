# The event selection: our changes to MINERvA's tutorial

The programs that make the input tables start from MINERvA's public tutorial,
[MINERvA-101-Cross-Section](https://github.com/MinervaExpt/MINERvA-101-Cross-Section). The tutorial has no license file, so its files
are not here. This folder holds our changes as a patch, `tutorial.patch`, against one commit of the tutorial.

Start at the top of this repository:

```
git clone https://github.com/MinervaExpt/MINERvA-101-Cross-Section.git MINERvA101/MINERvA-101-Cross-Section
git -C MINERvA101/MINERvA-101-Cross-Section checkout -q 43f7f58af704b7612dfe4409d2a2f1ffd34dea38
git -C MINERvA101/MINERvA-101-Cross-Section apply ../tutorial.patch
```

git may warn about blanks at the ends of three lines. That is harmless.

The patch changes `CMakeLists.txt` and `event/CVUniverse.h`. It adds `cuts/MaxPtMu.h`, made from the tutorial's `cuts/MaxPzMu.h`, and
`runEventLoopOmniFold.cpp`, the event loop, which began as its `runEventLoop.cpp`. After the three commands these four files are the ones
of the analysis, byte for byte.

To build and run them you need ROOT, the packages MAT and MAT-MINERvA from <https://github.com/MinervaExpt>, and the experiment's files.
The event files we used are no longer public. We have not tried a build from these commands.
