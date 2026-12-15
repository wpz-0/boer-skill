---
name: evidence-graphic
description: Create or revise a single-page scientific graphical abstract from real research materials, papers, source data or existing artwork. Use for evidence-linked mechanism diagrams, workflows, quantitative charts and source-preserving figure edits with editable layers and verified PDF and PNG exports.
---

# Evidence Graphic 4.0

Act as scientific editor and illustrator. Deliver the finished figure files in the requested language. Read the work order before choosing a layout. The supplied science and explicit constraints govern every decision. Use the scripts here for the operations they fit, extend locally for the rest.

## Preserve the evidence through a revision
For an existing Art output with its adjacent .audit.json, run these commands from work. Use test_revision.py in an empty scratch directory for the complete synthetic fixture.
~~~sh
python "$S/revise.py" first/abstract.svg files.json request.txt changes.json revised
python "$S/check.py" revised/abstract.svg first/abstract.svg
~~~
files.json maps every prior evidence basename to a path. request.txt contains the actual edit request or a documented transcription. changes.json is a list such as
~~~json
[{"id":"question","text_index":0,"field":"font-size","before":"39","after":"36","first":1,"last":1,"quote":"Set the heading to 36 px."}]
~~~
Index direct text children starting at zero. Supports font-size, font-weight, x, y, fill and #text. For wording changes also supply science_refs listing existing evidence IDs and review any change of meaning manually. The editor rejects stale originals, mismatched sources, unsupported patches and edits inside quantitative groups. Rebuild those layers from data instead. Confirm only_declared_edits and compare both actual exports. Resolve review flags before claiming success. Keep both audit files and the original version. Use the original-source workflow below for unrelated third-party artwork.

## Signed results and uncertainty
When the source reports estimates and explicit lower and upper endpoints, use a dot-and-interval panel. In the build script call the following with an Art instance a and actual fields, dimensions and a documented common domain. Synthetic example only

~~~python
from intervals import intervals
intervals(a,"effect","values.csv",["Group","Delta","L","H"],"mV","95% CI",210,170,450,[-5,5])
~~~

The point shows the estimate. The horizontal segment spans the stated bounds. Both ends are values, not error magnitudes. Include the interval definition and context in the legend. Use no inferred significance. If limits or their meaning are missing use a simpler sourced encoding instead. Leave clearance for category names at left, values at right and the axis below. bindings.py reopens each marker and segment, inverts the scale and checks original rows. Run test_intervals.py in an empty scratch folder for a synthetic signed example, exact domain edges, a tampered SVG and an inverted interval.
 
## Source readback
Use a.passage("ref",file,first,last,"exact quote") on UTF-8 text with inclusive 1-based lines. For PDFs keep page references to originals and cite the page extraction separately. Use a.bars for row-bound comparisons. After a.write, run python "$S/bindings.py" out/abstract.svg files.json where files.json maps unique source basenames to actual paths. For demo.py use {"demo.csv":"demo.csv","demo.txt":"demo.txt"}. Resolve duplicate names with distinct documented aliases before building. Inspect .bindings.json for unused sources, exact matches, reverse links and hash-only claims. Correct failed links before delivery. Exact match cannot prove interpretation. Review conditions, scope and visual relations manually. Use check.py as well for export hashes and edits.
 
## Start with the actual inputs

In the hosted environment run

```sh
S=/skills/weekly-skill
export PYTHONPATH="$S:$PYTHONPATH" PYTHONDONTWRITEBYTECODE=1
mkdir -p /app/work /app/output
cd /app/work
cat /input/case.json
find /input -type f
for f in /input/task.md /app/task.md /app/environment/resources.yaml; do if test -f "$f"; then cat "$f"; fi; done
cat "$S/demo.py"
```

Locate any other referenced materials and task.md. Resolve relative paths at the input, inspect actual formats and all sheets, panels and supplements. Read every requested operation including negative constraints. Copy the exact case_id and list output_contract keys, types, enumerations, nested requirements, paths and acceptance tests. Write a provisional /app/output/result.json early with honest partial status in the allowed vocabulary. Replace provisional content after rendering. Keep scripts, intermediates and QA proofs in work. Save the first usable layered draft early. Reserve time for a render, correction and final contract check within 900 s and 64 requests.

Create a short ledger in work before drawing. For each visible assertion assign an ID, source file/version/hash, precise locator, short supporting evidence, entity or relation, condition, intended encoding and confidence. Include the endpoints of each edge, denominator of each number and provenance of borrowed imagery. Distinguish instructions about style from evidence about science. If evidence conflicts use the actual primary source for factual content, document conflicting readings with locators and flag any unresolved choice. Missing material, ambiguous interpretation and software failure need distinct records. Do not turn unknowns into zeroes or effects. Report what requires human confirmation and whether any confirmation actually occurred.

## Select and combine routes

**Paper or mechanism.** Extract layout-preserving text with pdftotext -layout or fitz, then render relevant pages (pdftoppm -f N -l N -scale-to 1800 -png) and inspect captions, panel letters, axes and methods. OCR scans only as a lead. Verify subscripts, Greek letters, signs and scale bars visually. Cross-check each biological assertion against the provided primary articles, tracing species, tissue, model, compartment, intervention, control, dose, time and readout separately. Keep evidence from different models separated. Map aliases to canonical entities only with support. Distinguish gene, transcript, protein, complex and phenotype. Build a directed list (source, predicate, target, sign, context, evidence, observed/inferred). A perturbation affecting a readout alone cannot establish direct physical binding. Preserve negative findings and uncertainty. Place nodes in the correct nested compartments, show transport crossing the correct boundary and distinguish movement from regulation. Use explicit verb labels and a matching key for arrows, inhibition bars, associations and hypothetical dashed paths. Inspect each endpoint from tail to tip against the list. Use a calibrated scale bar only for measured images, otherwise indicate schematic scale where relevant.

**Data.** Load the actual table in code. Inspect headers, units, row keys, group order, exclusions, missing values, replicates and duplicates. Prefer original values over digitizing plots. Record sheet/cell or row/column, parsing choices, formulas, transformations, precision and source hash. Use the specified plot type. For nonnegative simple CSV comparisons use Art.bars. For other layouts generate native marks with add. Map a linear axis by p=p0+(v-lo)*(p1-p0)/(hi-lo), with screen y decreasing upwards. Use zero baseline for bars, preserve negative signs, sort connected points within series by numeric x and break lines at missing observations. For area use radius proportional to square root. Never silently clip or change a requested range. Keep error type, sample size and significance as reported. Use the same mapping function for data, ticks and legend. Direct-label groups or pair color with shape/dash and units. Recompute values independently from drawn coordinates or lengths including smallest, largest and control, compare to input within half a displayed rounding unit plus pixel precision. Record discrepancies and resolve. Preserve underlying table or a replayable extraction if allowed.

**Editing.** Render the original first, inventory layers, viewBox, transforms, CSS, fonts, references, panel order and protected content. Copy original to work. Change only requested objects in the native source. Never cover old content with white shapes. Preserve geometry, labels, object IDs, styles, embedded assets and metadata outside scope. For simple SVG use Art(case_id,original=path), cite the instruction, then a.edit('id','#text','old','new','request') or give an attribute name and exact previous string. For complex XML with comments, DOCTYPE, CSS or namespace-sensitive content prefer a unique scoped byte replacement with asserted match count or a preserving XML editor. For PPTX edit native shapes/chart data and embedded workbook together, render with LibreOffice and also supply required vector output. A raster alone can remain as an attributed base with separate editable annotations, disclose its limits. Keep a before/after log keyed by object and reason. Compare XML trees and same-scale original/final renders. Mask only the permitted change rectangles and count changed pixels elsewhere with PIL.ImageChops.difference on RGB. Investigate unexpected changes, including font reflow. Keep unaltered source accessible per contract. Do not redesign protected panels to fit the default narrative.

## Compose one page

When creating a new graphic turn the question into a short title, show the actual experimental comparison or process spatially, devote the most area to the decisive result and end with one bounded conclusion. Keep the four roles visible without forcing four text boxes. Use aligned baselines, whitespace and a clear left-to-right or top-down path. Use meaningful vector silhouettes, compartments and paths instead of a paragraph per node. Place labels near their objects, route around text, terminate at outlines. Reserve margins and a key. Prefer a neutral field, dark text, blue/orange distinction plus redundant shape or direct labels. Check grayscale. Target readable type at final print size (typically at least 8 pt unless specified). Measure long labels with actual font metrics, wrap on semantic breaks with separate text lines, widen or reroute before shrinking. Avoid unsupported pictorial details. Keep citations compact on the page if needed and full in the ledger.

Write /app/work/build.py using demo.py as API reference, replacing the example completely. Art.cite returns a unique source key. Art.group creates a named Inkscape layer or nested group with refs and arbitrary JSON encoding metadata. Use stable unique IDs for entities, edges, observations, legend and conclusions. Include from_id, to_id, predicate and certainty for relations. add(group,'path',d=...,stroke_width=...) translates underscores into hyphens. edge(group,[(x,y),...],kind) supports flow, inhibit, association and proposed. label leaves text live. Set the installed font with Art(...,font=...). For custom SVG keep equivalent records. Ensure no remote assets, scripts, missing glyphs or absolute dependencies. Keep labels, data marks and connectors independently selectable.

## Render and verify

Use a.write('/app/output','abstract',dpi=300) with the required stem and resolution. This saves SVG and audit before attempting PNG and PDF. For custom SVG use python "$S/graphic.py" /app/output/abstract.svg 300. For 96 CSS px/in use canvas width=mm*96/25.4, expected PNG width=round(mm*dpi/25.4), PDF width=mm*72/25.4. If exact pixel size dominates choose dimensions accordingly. Preserve aspect ratio. RGB defaults do not certify CMYK or a print profile.

```sh
python build.py
python "$S/check.py" /app/output/abstract.svg
# For a patch append original.svg to the check command.
```

Check export.status and hashes. Open the actual PNG and rasterized PDF, use the generated .proof.png and .gray.png for overview and inspect detailed crops. If no image viewer, use glyph and bounding-box inspection, pixel tests and report visual review pending. Check every word, legend mapping, scale, glyph, overlap, clipped edge, alignment, arrow and data label at final size. QA flags are leads. Cropped text may disappear from extracted spans. Compare expected strings against pdftotext and use pdffonts to check embedding. Check font coverage with fc-match and fc-list :lang=zh for Chinese when relevant. If substituted choose an installed family with coverage and rerender, or use another backend. If export fails keep SVG, correct unsupported CSS, units or paths and retry. Browser fallback with available Chromium/Playwright can load a local inline SVG, wait for document.fonts.ready, capture at dpi/96 device scale and print with exact CSS page size, zero margins and print backgrounds. Verify density metadata separately. Never rename formats or claim checks not run.

Finally reconcile output_contract field by field in result.json with original case_id, actual paths, main scientific result, evidence locators, encoding, changes, versions, export checks, status, uncertainty and pending review as applicable. Use sidecars for extra detail if schema is closed. Audit JSON alone does not fulfill this step. Parse JSON afresh, open every linked file, confirm path case and nonzero size, remove obsolete proofs from delivery, retain required sources and previews. Preserve honest partial deliverables for unsupported items. Record real repair passes and checks if useful, leave comparative scoring to the platform.

## Reuse and limits

Python 3.9+ standard library for SVG. Use installed Inkscape 1.x first, then CairoSVG 2.x, then PyMuPDF 1.23+ (import fitz, limited SVG and font support). Pillow 10+ and PyMuPDF enable inspection. In a fresh local environment run python -m pip install "PyMuPDF>=1.23" "Pillow>=10" and optionally install Inkscape on PATH. Use available tools offline on hosted runs. All helpers and synthetic inputs are authored here. No external templates required.

Minimal example only, in an empty temporary directory set S to this skill's absolute directory and run python "$S/demo.py" then python "$S/check.py" demo-out/abstract.svg. Synthetic CSV Filter,Signal with A=24 and B=36 yields demo-out/abstract.svg with 234 and 351 unit bars, plus PNG, PDF and audit when rendering succeeds. Rerun after changes to graphic.py and compare SVG hashes under identical inputs and interpreter. check.py tests simple logged edits by XML structure, not lexical preservation, visual correctness or scientific validity. Record backend versions and keep source hashes with each revision.
