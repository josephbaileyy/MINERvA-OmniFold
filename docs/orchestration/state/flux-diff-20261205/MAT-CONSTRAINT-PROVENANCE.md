# MAT constraint-file provenance (receipt for JE's sec2 sentence; R9)

Two public GitHub API reads of MinervaExpt/MAT, recorded. The raw JSON is not committed; its sha256 is listed.
- GET https://api.github.com/repos/MinervaExpt/MAT/commits/b09e08963b7f5a2d255768b0aae3e497b5478087 2026-12-05T08:29:38Z sha256=ef2656780c4480ef6042282b1270f3d7cf207728925bc747adc0977c5993d6b0
- GET https://api.github.com/repos/MinervaExpt/MAT/commits/f95d67325e3623b64519ba3367749d237860cc31 2026-12-05T08:29:38Z sha256=f1e6a577062225910221f4d9d4c9a6d5aa1b29a89722d27cf769c01274562c06

## b09e08963b7f5a2d255768b0aae3e497b5478087 (2021-08-31T15:19:11Z)
Message: "Changed to use the new flux constraint. It now uses the same one for all playlist"
PlotUtils/FluxReweighter.cxx, the complete patch from the API, verbatim (one hunk):
```
@@ -501,22 +501,32 @@ namespace PlotUtils
       if (iplaylist == 1) {
         filename+="/FluxConstraints/nu+e_eroica.txt";
       }
-      //This is the nu+e method
+      //Using the combined fhc+rhc+imd constraint
+      else if (iplaylist == 2 or iplaylist==3) {
+      	filename+="/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt";
+      }
+
+      //This is the nu+e method with fhc measurement
+      /*
       else if (iplaylist == 2) {
 	filename+="/FluxConstraints/nu+e_ME_spectrum.txt";
       }
-
+      */
+      
       //This is the IMD method
       /*
       else if (iplaylist == 2 or iplaylist==3) {
 	std::cout << "I am running with the IMD constraint" << std::endl;
       	filename+="/FluxConstraints/IMDweights_unordered.txt";
       }
       */
+      //This is the nu+e method with rhc measurement
+      /*
       else if (iplaylist ==3){
-        filename +="/FluxConstraints/sorted_nu+e_ME_RHC_spectrum.txt";
+        filename +="/FluxConstraints/sorted_nu+e_RHC_Final.txt";
 
       }
+      */
       _constrainer->LoadConstraint( "nu+e", filename );
 
       _constrainer->SetSpectatorCorrectionStrategy("Flux_BeamFocus", MnvHistoConstrainer::PRESERVE_FRACTIONAL_ERR);
```

## f95d67325e3623b64519ba3367749d237860cc31 (2022-07-15T12:03:14Z)
Message: "Added updated functions GetTargetFluxMnvH1D() and GetDaisyParamMnvH1D() for neutrinos and antineutrinos using combined nu-e + IMD flux constraint. Old functions are commented out."

## FluxReweighter.cxx:504–507 at 35097b65ab1680db8058f9ede18fecffdc3a1ea3 (file sha256 4576346d…, fetched 2026-12-05T08:05:53Z)
```
      //Using the combined fhc+rhc+imd constraint
      else if (iplaylist == 2 or iplaylist==3) {
	filename+="/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt";
      }
```

**What this record shows.** For ME playlists, MAT at 35097b65 loads the combined FHC + RHC ν-e + IMD constraint file. That has been so since b09e08963b. Before that commit, the active ME branch (`iplaylist == 2`) loaded `nu+e_ME_spectrum.txt`. The commit wrapped that branch in `/* */` (hunk above).

**What it does not show.** None of these sources names the publications behind the RHC ν-e or IMD inputs. The constraint files live in MParamFiles, which is not public (`repos/MinervaExpt/MParamFiles` returns 404).
