#import "config.typ": *

#align(center)[
    #text(size: 18pt, weight: "bold")[Reflectarray with LP $->$ CP Polarization Conversion] \
    #text(size: 14pt)[Deepdive on potential thesis topic] \
    #link("https://typst.app/project/wBQGVX8CTMedKqXLVoBbtb")[Online Version]
]


#show: conf

#outline()

#pagebreak()
= Reflectarray with LP $->$ CP Polarization Conversion
This document focuses on a potential topics of reflectarrays with unit cells that exhibit form-birefringerence -- that is they exhibit anisotropic properties. It builds on the general reflectarray and material observations recorded in `reserach.typ` file.

#pagebreak()
= The Idea: Form-Birefringent Unit Cells

== Physical Mechanism
- Form birefringence creates an anisotropic medium using subwavelength features, so the incident wave does not resolve the individual physical boundaries and instead sees a homogenized anisotropic medium.
  - This can be achieved either with asymmetric voids/pillars, or by combining two or more isotropic materials into a subwavelength grating whose composite response is anisotropic @Isakov2018.
  - Effective refractive index differs for electric fields polarized parallel ($n_parallel$) versus perpendicular ($n_perp$) to the structural axis.
- *Design rule for LP-to-CP conversion:*
  - When a linearly polarized wave is incident at $45 degree$ to the structural axis, its parallel and perpendicular components travel at different phase velocities and emerge with a differential phase delays.
    $ Delta phi = (2 pi f d) / c_0 (n_parallel - n_perp) $
  - Setting $Delta phi = pi / 2$ (quarter-wave retardation) while keeping the two transmitted amplitudes roughly equal (This won't be possible to achieve.) converts the linear input into a circularly polarized output.
  - This was actually used by @Hao2020 where the unit cell had this anisotropy, however phase shifts was mainly a function of height

== Reflectarray Application
- Reflectarray can be designed with unit cell that exhibits such anisotropy to have additional function aside from beam focusing
  - *Polarization transformation* (CP generation or LP-to-CP conversion).
  - *Polarization purification:* since most real feeders exhibit some cross-polar reception, the array can be designed so that only the desired polarization is focused, thereby improving cross-polar discrimination (XPD) of the overall system.
- Basic ideal for the new cell design comes from @Massaccesi2023
  - @Massaccesi2023 achieved a flat reflectarray, comprised of unit cell with square footprint with variable square hole.
  - New cell design would have an elliptical (or rhombic) cutout in place of a symmetric void - with major axis of the body being oriented along the diagonal of the square.
  - the ellipse/rhombus presents a different effective permittivity along its major and minor axes, and thus a different reflection phase per polarization.
  - Conventional polarization-controlling reflectarrays rely on blocks of differing height to obtain the per-axis phase, like @Cheng2022
  - What hasn't really been tried is constructing an array of uniform height where the two degrees of freedom (necessary to tune $n_perp$ and $n_parallel$ independently) are achieved in geometry changes in $x$ and $y$ directions
  - Such design could enable easier addition of some covering to make the final reflectarray smooth at the surface futher enhancing it's mechanical properties
  - Or possibly in order to improve printability the unit cell could be inverted -- instead of elliptical cutouts printing elliptical pillars.
- Phase shifting mechanism of the cell will then rely on it operating near resonance
  - Single resonance can give up to 360 degrees of phase change.
  - Due to Form Form-Birefringence the resonance will be slightly shifted between two axis.

== Geometry

=== Array Size

Using basic gain formula
$
  G = eta (4 pi A)/(lambda_0^2),
$

a gain of the reflect array can be estimated. Assuming aperture efficiency of 40~%, closed to what was achieved by @Massaccesi2023 using $0.3 lambda_0$ size cells, @Beccaria2025 achieved 50~% with $0.4 lambda_0$ size. Table bellow shows rough gain estimation for a square aperture (Since the print bed is square there's no reason to consider any other geometry).

#align(center)[
  #table(
    columns: 7,
    align: center,
    [*Aperture Size* ($lambda$)],
    [*Gain* (dBi)],
    [*Size 10 GHz* (mm)],
    [*Size 15 GHz* (mm)],
    [*Size 20 GHz* (mm)],
    [*Size 25 GHz* (mm)],
    [*Size 30 GHz* (mm)],

    [6], [22.5], [180], [120], [90], [72], [60],
    [8], [25.07], [240], [160], [120], [96], [80],
    [10], [27.01], [300], [200], [150], [120], [100],
    [12], [28.60], [360], [240], [180], [144], [120],
    [14], [29.94], [420], [280], [210], [168], [140],
    [16], [31.10], [480], [320], [240], [192], [160],
    [18], [32.12], [540], [360], [270], [216], [180],
    [20], [33.03], [600], [400], [300], [240], [200],
  )
]

=== Unit Cell Size

All text bellow is taken from @Nayeri2018.
The standard rule for reflectarrays is that the unit cell periodicity should be $<= lambda_0/2$ at the design frequency to avoid grating lobes.
Dimension of $lambda_0/2$ seems to be the standard in other literature.

#align(center)[
  #table(
    columns: 3,
    align: center,
    [*Periodicity* ], [*Advantages*], [*Disadvantages*],
    [$lambda_0/2$], [Standard; sufficient phase range ($300 degree$); good for large apertures], [narrower bandwidth],
    [$lambda_0/3$],
    [Better aperture sampling; wider bandwidth; lower element losses],
    [Reduced phase range; steeper phase slope (more quantization error)],

    [$lambda_0/4$],
    [Even wider bandwidth; further loss reduction; better for small-to-moderate arrays],
    [Phase range severely restricted; would necessitate multi-layer design or high $epsilon_r$ material],
  )
]

Especially if the thesis will be focused on creating reflectarray with additional capabilities like polarization transformation it's not worth to consider other cell designs then with $lambda_0/2$ base dimension.

In terms the heigh, higher cell will mean A) larger losses in the dielectric and B) being more susceptible to incidence angle changes.

=== Conclusions for this topic.
Typical FDM printer print bed is in the range of 200 to 300~mm. For SLA most are between 120 to 150~mm.
As the thesis will be mainly research focused a aperture size could be on the lower end - between 8 to 12 $lambda_0$ giving size that should be printable on FDM even at 10 GHz and SLA till 25 GHz assuming 150~mm print bed.

As for unit cell size, bandwidth here isn't the primary consideration.
Usable range of frequencies will be already limited plenty by the range in which polarization conversion will work as intended.
Thus unit cell smaller than $lambda_0/2$ doesn't really make that much sense.



== Problems and Open Questions
- *Phase-range coupling is the central difficulty:*
  - The unit cell must supply $Delta phi_x = 360 degree$ while maintaining $Delta phi_y - Delta phi_x approx 90 degree$ across the entire phase range.
  - This effectively requires a single cell geometry that has to cover range of $0 degree$ to $450 degree$ while the orthogonal axis tracks it with a constant offset.
  - This is a substantially harder problem than a single-polarization element.
  - Block-based CP transformers side-step this by offsetting the $y$ component in height relative to $x$.
- *The phase range of the available reference designs is insufficient:*
  - Assuming a smaller, compact aperture fed by a reasonable illuminator, a reduced maximum phase of roughly $300 degree$ might be tolerable -- but even that demands coverage out to about $390 degree$ in the converted axis.
  - Existing dielectric reflectarray elements fall short of this.
    - @Zhang2017 reached only $270 degree$ with $epsilon_r = 2.75$ and needed a custom composite at $epsilon_r = 4.4$ to cover desired range.
    - @Beccaria2025 required $epsilon_r = 7.5$ to reach roughly $300 degree$.
    - The core reference @Massaccesi2023 covered only about $200 degree$ (The exact value is not stated in the thesis, I'm judging from the phase curves they've listed), though this is quite extreme case.
  - The gap between required and available phase range is therefore the primary feasibility risk, and it pushes the design toward utilizing materials with the highest workable permittivity.
- *Manufacturing feasibility is in tension with the required geometry:*
  - *SLA:* has the resolution and build area to realize a compact reflectarray at higher frequencies, but high-permittivity resins are prohibitively expensive.
  - *FDM:* the filament availability problem is largely solved, but print resolution is the limiting factor -- the unit cells are small and the anisotropic cutout geometry is not straightforward to print.
    - While precision of nozzle positioning on more advance printers is in the ranges of single, tens micrometers nozzle diameter is normally 0.4~mm.
    - While 0.2~mm nozzles are available and I think that Zetamix filaments should still be printable with them, even at 0.2~mm the resolutions is far behind what SLA can achieve.
    - The narrow gaps at the tips of an elliptical cutout may fall below the printer's reliable feature size, causing inconsistent extrusion or incomplete fill; a rhombic cutout fares somewhat better but is not a complete solution.
    - In addition the addition of material on walls -- print being slightly bigger then designed requires consideration during design of the print model - which will slightly differ from the optimized model.
  - Mitigations:
    - Lower the design frequency so that resolution is less critical, at the cost of build-area problems.
    - Invert the design so that the anisotropic features are pillars rather than voids, avoiding thin walls that must be dimensionally accurate.
- *Design challenges:*
  - Because the two polarizations are coupled through a single geometry, the per-axis reflection phases cannot be tuned independently.
    - Incidence angle stability is up to questions. I would assume that ellipse would fair better then rhombus, but how well will the phase delay properties be kept across the array is hard to estimate.
  - Computer optimization is required to converge on a cell that meets both the total range and the $90 degree$ offset simultaneously.
  - I don't think this will be that big of a problem - S parameters for many different configuration of major - minor axis combos can be computed, surrogate model with Gaussian Processes or Polynomial Response created and configurations for each phase delay discovered on that.

#pagebreak()
= Materials
- The unit cell is an all-dielectric, additively manufactured, so the material system sets both the achievable permittivity contrast (and therefore the attainable phase range) and the loss.
- *FDM with Zetamix* $"TiO"_2$ (up to $epsilon_r = 10$) is the leading candidate: uniform filler distribution, a reproducible permittivity ladder, and no sedimentation issue.
- *SLA with a manually loaded resin* offers resolution and build-area headroom but carries the sedimentation risk and an unverified printability assumption.


== The Baseline-Polymer Permittivity Ceiling
- Unloaded SLA and FDM polymers usually exhibit low relative permittivity, roughly $epsilon_r$ between 2.0 and 3.0.
  - This ceiling limits the phase range obtainable from geometry alone, which is exactly the constraint identified above.
  - A polarization-converting cell needs independent control of two orthogonal reflection phases, so the phase-range limitation is even more restrictive than for a single-polarization reflector.
- Micro-voids from high feedstock viscosity and the natural result of FDM layering process depress the bulk dielectric constant.
- Hygroscopic polymers take up moisture, which further raises $"tan" delta$ and lowers $epsilon_r$.

== High-Permittivity FDM Filaments
- High-permittivity filaments are made by blending the polymer matrix with ceramic nanoparticles such as barium titanate, titanium dioxide, or alumina.
  - For FDM systems the ceramic filler does not sediment as it does in liquid photopolymer systems, so the filler distribution remains uniform across the print.
- @ZetamixEpsilon offers a family of $"TiO"_2$-loaded materials with $epsilon_r$ of 2.2, 4.5, 7.5, and 10 at 100~% infill.
  - At 35~% infill the nominal $epsilon_r = 7.5$ material drops to around $epsilon_r = 2$.
- @Zhang2017 obtained comparable material by manually adding submicron additives to a base PREPERM filament.
- Practical conclusion for this thesis:
  - The Zetamix $"TiO"_2$ family is the most reproducible FDM option.
  - It's also easiest to get filament with high permittivity for any plausible 3D printer type.
  - The $epsilon_r = 10$ grade provides headroom to test whether the required phase shifts are even realizable before committing to a lower-permittivity material.

== Photopolymer and Ceramic-Loaded Resins (SLA)
- In SLA and other liquid-resin processes, dense ceramic fillers undergo gravity-driven sedimentation before UV curing.
  - This induces an unintended anisotropic permittivity gradient along the vertical build axis.
  - Non-uniform particulate distribution also inhibits the maximum achievable effective permittivity.
- Most ceramic-loaded photocurable resins do not reach high permittivity because the additive concentration is kept small
  - @Whittaker2023 indicates values around $epsilon_r approx 4$.
  - This is below what the phase-range analysis demands.
- Higher permittivity resins are created by loading base resin with $"BaTiO"_3$ nanoparticles.
  - Manufacturer data for 3Dresyn HP1 BTO70 lists $epsilon_r$ between 8 and 9 with loss tangent below 0.04 across 10-20~GHz range @3DresynHP1BTO70.
  - However, they are prohibitively expansive.
  - Loss factor of these resins is usually rather high -- base resin is already fairly lossy, and barium titanate suffers from additional dipole relaxation losses on higher frequencies.

#pagebreak()
= Measurement of the Unit Cell #TODO
- I need to measure phase delay in two principal axis at 90 degree incident angle illuminated by a lineary polarized source.
  - Waveguide out of question -- incidence angle changes with frequency.
  - Dielectric waveguide esque structure could maybe be used.
  - Free space to complicated.
  - Parallel plate?

#pagebreak()
= Simulation of Unit cell
- An all-dielectric unit cell with:
  - A square footprint of $lambda_0 / 2 times lambda_0 / 2$ where $P = c_0 / (2 f_0)$.
  - An elliptical pillar whose major axis is aligned with the *diagonal* of the square, i.e. rotated $45 degree$ relative to the array axes.
  - A base substrate layer below the pillar.
  - $epsilon_r in [7, 10]$; the headroom value used in the study is $epsilon_r = 9$.
- Because the ellipse presents a different projected cross-section to the x- and y-polarized waves, the two polarizations see different effective permittivities. This is the form-birefringence mechanism.

== CST Setup

=== Create the project
- `File -> New -> Microwave & RF / Optical -> Unit Cell`.
- Set the frequency range (e.g. 25-35 GHz for Ka-band) and units (mm, GHz, ns).

=== Define parameters
- Open `Home -> Parameter List` (`Ctrl + P`) and add:

#align(center)[
  #table(
    columns: 3,
    align: center,
    [*Name*], [*Value*], [*Description*],
    [`f0`], [30], [Design frequency (GHz)],
    [`P`], [5.0], [Unit cell period, $lambda_0 / 2$ at 30 GHz],
    [`epsilon_r`], [9], [Material permittivity],
    [`a`], [1.5], [Ellipse semi-major axis (mm)],
    [`ratio`], [2], [Aspect ratio $a / b$, always $> 1$],
    [`b`], [`a / ratio`], [Ellipse semi-minor axis (mm)],
    [`H_pillar`], [3.8], [Pillar height (mm)],
    [`H_base`], [0.6], [Base substrate thickness (mm)],
  )
]

- Defining `b = a / ratio` with `ratio > 1` enforces $a > b$ automatically, so the sweep only searches half of the parameter space.

=== Build the geometry
- *Ground plane:* `Modeling -> Brick` (`Ctrl + B`), name `ground`, X and Y from `-P/2` to `P/2`, Z from `-H_base` to `0`, material `PEC`.
- *Base dielectric:* `Ctrl + B`, name `base_dielectric`, X and Y from `-P/2` to `P/2`, Z from `0` to `H_base`, new material `Zetamix_eps9` with Epsilon set to `epsilon_r`.
- *Elliptical pillar:* CST has no native elliptical-cylinder primitive, so extrude a 2-D ellipse:
  - `Curves -> Ellipse`: centre `(0, 0, 0)`, radius X `= a`, radius Y `= b`.
  - `Curves -> Transform -> Rotate`: select the curve, axis z, angle `45`.
  - `Modeling -> Extrude Curves`: select the rotated ellipse, height `H_pillar`, name `pillar`.
  - `Modeling -> Transform -> Translate`: `pillar`, Z `= H_base`.
- *Boolean union:* `Modeling -> Boolean -> Add`, first `base_dielectric`, then `pillar`.

=== Boundaries and ports
- The Unit Cell template pre-configures these; verify them:
  - `Simulation -> Boundaries`: X and Y set to `unit cell`, Zmin set to `electric (Et = 0)`, Zmax set to `open (add space)`.
  - `Simulation -> Ports`: the Floquet port exists by default. Open its properties and ensure Mode 1 (TE00) and Mode 2 (TM00) are enabled.
- #INFO because the pillar sits at $45 degree$, the structural eigenmodes are rotated relative to the global axes. Cross-terms `S1,2` and `S2,1` will therefore be non-zero. This is an expected consequence of the birefringence, not an error.

=== Solvers
- Frequency domain simulator was used.
- Adaptive meshing was used, to secure it's accuracy while maintaining good perforamce a frequency bandwidth od 1 GHz at $f_0=30$~GHz was used.

== Simulations Results
- Initial simulations ran with low sampling of `a` and with `ratio=1`.
  - Simulations results were similar to those seen in @Beccaria2025.
  - Structure behaved generally as expected - at higher permittivities ($>= 7$) structure exhibited multiple resonance at reasonable height, leading to the slope being too steep.
  - Within a single resonance the highest achieved phase range with slope of $<= 400 degree/"mm"$  was around $320 degree$.
  - Void structure didn't exhibit significantly better behavior in order to justify it.
  - Later when `ratio` was introduced phase range of the cell decreased significantly.
- Behavior of the UC was too complex to optimize by hand $->$ surrogate model based modeling and optimization on that model was used.
- #TODO Finish this sections.
  - Conclusion of the preliminary study.
  - Need to export plots from the data explorer, not just for `ratio=1`.
  - Idk more boring stuff.



#pagebreak()
= Surrogate Model

== Why a Surrogate Is Needed
- The feasibility study established that the phase behavior of the elliptical pillar cannot be predicted analytically.
  - There is no closed-form solution for a truncated elliptical dielectric resonator on a grounded substrate
- At the same time the design problem is not a single evaluation but a search.
  - Each element of the final reflectarray needs a geometry that realizes its own required phase, and the array contains hundreds of elements.
  - On top of that the geometry has to be chosen such that the $90 degree$ inter-axis offset is preserved across the whole phase range.
- Evaluating that by full-wave simulation is not viable:
  - A single CST solve costs tens of seconds if not minutes.
  - The design space spans five parameters, and the search would have to be repeated for every element of every candidate array.
  - CST Doesn't produce results in eigenmodes - so before any optimizer would run results would need to be rotated.
- A surrogate model replaces the full-wave solve with a cheap regression that maps geometry to response,
  - Search runs on the model and only the final candidates are verified in CST.
  - This is the standard role of surrogate modeling in simulation-driven design @Forrester2008.
  - TODO: later go through Forrester2008 bit more and make the text more complete. It doesn't talk about MLP modeling, ends on support vectors predictors, who precede MLPs.

== Requirements on the Model
- The model must predict at two quantities per configuration:
  - The phase delay along each principal axis.
  - The phase difference between them.
  - If we want to consider frequency bandwidth then also slope would be  nice.
- Phase must not be regressed directly.
  - It wraps at $360 degree$, so identical geometries would map to both $0 degree$ and $360 degree$ and any regressor would average them toward $180 degree$ at every wrap boundary.
  - Adding more data does not fix this; it makes the model more confidently wrong.
- The model therefore predicts the four components of the two complex principal reflection coefficients:
  $ bold(R)_"major" = a + j b, quad bold(R)_"minor" = c + j d $
  from which every quantity of interest is derived:
  $ phi_"major" = angle(R_"major"), quad Delta phi = angle(R_"minor" dot R_"major"^* ) $
  This is continuous through resonance, bounded by $|R| <= 1$ for a passive structure, and makes $Delta phi$ a derived quantity rather than a second independent target.
- Usually in surrogate model two basic approaches are used - Polynomial Response Surfaces and Gaussian Processes (one of Radial Basis Funcion models, it's more generalized for is Kriging) @Forrester2008
  - Both natively supply confidence intervals, which can be of great help in the optimization process.
  - Both are able to achieve results on relatively small dataset.

== Why Polynomial Response Surfaces Were Discarded
- A polynomial response surface is a global low-order fit $y = bold(X) beta$, attractive because it has no hyperparameters and is fitted by a single linear solve.
- It is inappropriate here because the response is dominated by a resonance.
  - Near resonance the phase slope reaches several hundred degrees per millimetre of geometry, so a low-order polynomial cannot represent the curve at all.
  - Raising the order to capture the resonance makes the number of basis terms grow combinatorially in five dimensions.
- The data requirement then becomes larger than the full-factorial sweep the surrogate was meant to avoid, which defeats the purpose.

== Why Gaussian Processes Were Discarded
- A Gaussian process was the natural alternative: it gives a posterior variance for free, which is the correct confidence interval, and it is designed for small sample sizes.
- Two reasons ruled it out.
  - *Multiple independent models.*
    - A GP regresses one scalar output at a time, so four complex components require four independent GPs.
    - Each fits its own length scales, the four can disagree with each other, and each can independently violate $|R| <= 1$.
    - There is no shared representation, even though the major and minor axes are the same physics seen from two directions.
  - *Sample efficiency is not the binding constraint.*
    - The main advantage of a GP is that it works with a few dozen samples.
    - Here the CST sweep can be run repeatedly overnight and produces on the order of $10^4$ configurations, so that advantage is not needed.
    - At that sample count a neural network matches or exceeds a GP while training faster per sample.
- The Gaussian process is therefore not used. If MLP will not work I will try it or Kriging model or some other modification.

== Multi-Layer Perceptron
- The chosen model is a single multi-layer perceptron with one shared latent representation and five outputs, which resolves the multi-model objection directly -- one training run, one set of hyperparameters, and a network that learns the coupling between the two axes.

=== Input Features
- The raw parameters $(a, "ratio", P_"ratio", epsilon_r, H_"pillar", H_"base")$ are a poor coordinate system for a regressor: they do not scale with frequency and they do not expose the physics.
  - As there is no closed-form solution for the response there isn't an exact set of features which would describe the problem best.
  - They are instead chosen so that the network is handed the quantities that the approximate theory says govern the behavior, leaving it to learn only the correction.
- All features are normalized to the design frequency, so that the $30$ to $15$~GHz scaling leaves them invariant.

==== Geometric and material features
- *Cell footprint* $P \/ lambda_0$, the periodicity normalized to the design wavelength.
  - Rather self explanatory, size of the UC needs to be captured by some parameter and $P_"ratio"$ is all things consider suited for it.
  - While parameter like Fill Fraction uses $P_"ratio"$ it's not recoverable from it - two cells can share a fill fraction while having different electrical size, and the electrical size sets the mutual coupling between adjacent elements, the grating-lobe threshold, and the lateral cutoff of the modes trapped in the cell. All three shift the phase response.
- *Normalized ellipse size* $a \/ P$, the semi-major axis relative to the cell.
  - The ellipse is described relative to the cell rather than in millimeters because the lateral boundary condition and the coupling to neighbours are governed by how much of the cell the pillar occupies, not by its absolute physical size.
    - For the same reason it also isn't scaled relative to $lambda_g$
  - It is the swept tuning variable, and it is retained directly rather than only through derived quantities because the phase response is not monotonic in it
    - It rises through resonance and then falls, so the network needs the coordinate itself in order to locate the resonance.
    - Of course resonance location is then also heavily affected by the aspect ratio or effective permittivities.
  - At worst this introduces a redundant representation alongside the fill fraction, which is the safer failure mode.
- *Fill fraction* $f = pi a b \/ P^2$, the ellipse area over the cell area.
  - This is the dielectric loading of the cell and the quantity that sets its effective permittivity, so it is much closer to physics than the semi-axis length alone.
  - Note that $P$ here is in millimetres, obtained as $P_"ratio" lambda_0$, so the ratio is dimensionless and invariant under the $30$ to $15$~GHz scaling.
- *Electrical pillar height* $(H_"pillar" \/ lambda_0) sqrt(epsilon_r)$, and the same for the base layer.
  - The reflection phase of a grounded dielectric slab is governed by its electrical height, not its physical height, so normalizing by $lambda_0$ and by the refractive index $sqrt(epsilon_r)$ makes the feature scale-free and collapses the two independent variables into the one that matters.
  - The base layer is included separately because it is a structural element whose thickness is not required to scale with the cell.
  - If it is held constant while the frequency halves, the stack is no longer a scaled copy of itself, and the feature has to expose that.
- *Relative permittivity* $epsilon_r$ itself, which sets the $Q$ of the resonator and therefore how sharp the resonance is.

==== Anisotropy features
- *Aspect ratio* $a \/ b$ itself.
  - This is the direct geometric measure of elongation and controls the separation between the major- and minor-axis resonances, and hence the achievable phase difference.
  - It is kept on a linear scale. The physical chain from geometry to phase difference is
    $ a\/b -> "shape" -> N_a, N_b -> epsilon_"eff" -> Delta phi $
    and every step is algebraic or rational, none exponential or logarithmic. There is therefore no mechanism that would make the response logarithmic/exponential in elongation, and a transform would only degrade relative precision in the region where the sampling is densest, namely $a\/b -> 1$.
  - The depolarisation factors $N_a$ and $N_b$ are not carried as separate features.
    - They are deterministic functions of the ratio alone, and their effect on the response enters through the effective permittivities below, so including them as well would add no information.

==== Effective-medium features
- *Motivation.*
  - An anisotropic mixture has a different effective permittivity along each principal axis, and the anisotropy arises purely from the shape of the inclusions rather than from any anisotropy in the constituent materials.
  - The pillar is an isotropic dielectric, so the birefringence of the cell comes entirely from its elliptical cross-section.
  - The purpose of this section is to expose that mechanism to the network as a small number of derived quantities.
- *Step 1: the mixing rule.*
  - In the theory of mixtures, an inclusion placed in a host is depolarised by an amount that depends only on its shape.
  - The depolarisation factor $N_j$ along principal axis $j$ quantifies the fraction of the internal field removed by this effect; if it is zero the internal field equals the external one @Sihvola1999.
  - The factors of any inclusion satisfy $N_a + N_b + N_z = 1$, and for reference a sphere has $1\/3$ along each axis, a disc has $(1, 0, 0)$ and a needle $(0, 1\/2, 1\/2)$ @Sihvola1999.
  - For aligned ellipsoidal inclusions the anisotropic Maxwell-Garnett rule then gives the effective permittivity along axis $j$ as @Sihvola1999
    $ epsilon_("eff",j) = epsilon_m (epsilon_m + (epsilon_p - epsilon_m)(N_j + f(1 - N_j))) / (epsilon_m + (epsilon_p - epsilon_m) N_j (1 - f)) $
    where $epsilon_m$ is the host, $epsilon_p$ the inclusion and $f$ the volume fraction. The rule returns $epsilon_m$ as $f -> 0$, and recovers the familiar spherical form when $N_j = 1\/3$.
  - In this work the host is air ($epsilon_m = 1$), the inclusion is the printed dielectric ($epsilon_p = epsilon_r$), and the volume fraction is the fill fraction $f = pi a b \/ P^2$.
- *Step 2: the depolarisation factors of an elliptical cylinder.*
  - Sihvola gives the factors for ellipsoids, including closed forms for prolate and oblate spheroids, but not for cylinders @Sihvola1999.
  - The spheroid is the wrong shape class here anyway: a spheroid is a closed surface of revolution, whereas the pillar has a constant elliptical cross-section and flat ends.
  - The correct shape class is the elliptical cylinder, for which @Zhang2015 give the transverse factors
    $ N_a = b\/(a + b), quad N_b = a\/(a + b), quad N_z = 0 $
    with $N_a + N_b + N_z = 1$. The factors are named after the semi-axis they belong to rather than after a coordinate direction, because the ellipse is rotated by $45 degree$ relative to the array axes and the usual $x, y, z$ labels would be ambiguous here.
  - Zhang and Wu write the rule in an implicit, shape-weighted form rather than the explicit form used above:
    $ (epsilon_("eff",j) - epsilon_m) / (N_j epsilon_("eff",j) + (1 - N_j) epsilon_m) = f (epsilon_p - epsilon_m) / (N_j epsilon_p + (1 - N_j) epsilon_m) $
    Rearranging for $epsilon_("eff",j)$ yields the explicit expression given in step 1, so the two are the same relation. They state explicitly that in the quasi-static limit their result is exactly the Maxwell-Garnett rule @Zhang2015.
  - Two checks confirm the identification.
    - The circular limit $a = b$ returns $(1\/2, 1\/2, 0)$, consistent with Sihvola's statement that a circle corresponds to a depolarisation factor of $1\/2$ @Sihvola1999.
    - The thin-strip limit $b -> 0$ returns $(0, 1, 0)$, consistent with the needle limit @Sihvola1999.
  - Physically the behavior is the expected one: for a pillar elongated along $a$, a field applied along $a$ is barely depolarised, so $N_a$ is small, while a field across the minor axis sees $N_b -> 1$.
  - The anisotropy of the cell enters through $N_a != N_b$ alone. In the source's notation the factors associated with the surrounding cavity cancel for a square lattice, so no anisotropy is contributed by the lattice itself @Zhang2015.
- *Step 3: the resulting features.*
  - $epsilon_("eff,major")$ and $epsilon_("eff,minor")$, computed with $N_a$ and $N_b$ respectively.
  - Both depend on the fill fraction and therefore on the cell size: for a fixed $a$ and $b$, a larger cell means a smaller $f$, which pulls both values toward unity.
- *Where the model is an approximation.* The construction is an analogy used to generate features, not a predictive model of the cell, and the network is expected to learn the corrections. Three departures from the assumptions are worth naming.
  - *Dilute, separated inclusions.* Maxwell-Garnett assumes dilute inclusions embedded in a three-dimensional host @Sihvola1999, whereas the fill fraction here reaches a few tenths and the pillar is a single connected object rather than a dispersion of separate particles.
  - *The ground plane.* The structure is backed by a conductor, so it is a grounded slab rather than an inclusion in an unbounded host. This changes the absolute reflection phase but not the lateral anisotropy.
  - *The dielectric substrate.* The base layer of thickness $H_"base"$ sits beneath the pillar and is not part of the mixture model at all. This is the more significant omission, but it affects both polarisations in the same way, so it does not alter the anisotropy that these features are meant to capture. Rather than complicate the mixing rule with a second layer, the base thickness is carried as its own input feature and the network learns its effect.
  - Accordingly the effective permittivities should be read as physically motivated coordinates that encode the *shape-driven anisotropy* of the cell, not as quantitative predictions of its permittivity tensor.

==== Summary
#align(center)[
  #table(
    columns: 4,
    align: (left, left, left, left),
    [*Feature*], [*Expression*], [*Units*], [*Purpose*],
    [`p_ratio`], [$P \/ lambda_0$], [--], [electrical size of the cell; coupling, grating lobes],
    [`a_over_P`], [$a \/ P$], [--], [normalized ellipse size; locates the resonance],
    [`fill_fraction`], [$pi a b \/ P^2$], [--], [dielectric loading of the cell],
    [`h_pillar_electrical`], [$(H_"pillar"\/lambda_0)sqrt(epsilon_r)$], [--], [electrical height of the pillar],
    [`h_base_electrical`], [$(H_"base"\/lambda_0)sqrt(epsilon_r)$], [--], [electrical height of the base],
    [`ratio`], [$a\/b$], [--], [geometric elongation; drives $Delta phi$],
    [`eps_r`], [$epsilon_r$], [--], [resonator Q],
    [`eps_eff_major`], [MG with $N_a$, $f$], [--], [loading seen by the major axis],
    [`eps_eff_minor`], [MG with $N_b$, $f$], [--], [loading seen by the minor axis],
  )
]

=== Outputs
- The network predicts the real and imaginary parts of both principal reflection coefficients at the design frequency, plus one frequency-domain descriptor:
  $ bold(y) = [ "Re"(R_"major"), "Im"(R_"major"), "Re"(R_"minor"), "Im"(R_"minor"), dot(phi)_"major" ] $
  - $dot(phi)_"major"$ is the major-axis phase slope in $"deg"\/"GHz"$, obtained as the gradient of a least-squares linear fit of the unwrapped phase across the simulated band.
    - A linear fit is used rather than a two-point difference because the band is narrow and finite differencing would amplify numerical noise.
  - The slope is the standard proxy for element bandwidth: what limits a reflectarray is the *variation* of phase with frequency, not its absolute value.
  - Band spread and a resonance-in-band flag are deliberately *not* targets. (#INFO these are extracted features in the code #TODO describe these later in how the code works)
    - Spread is a consequence of the slope plus curvature, so predicting both would be redundant and potentially inconsistent.
    - Resonance flag is a classification quantity better used to filter samples than to be predicted.
- *Why not a resonance frequency.*
  - Most configurations have no resonance inside the simulated band, so a resonance frequency would be undefined for the majority of samples and defined for a minority.
  - That would require masked losses and would bias training toward the resonant subset, which is exactly the kind of ragged target the complex-coefficient parameterisation was chosen to avoid.

=== Architecture and Training
- *Architecture.*
  - Roughly three hidden layers of width $128$, with a smooth activation (SiLU, ELU or GELU) and a linear output layer.
  - Depth beyond four rarely helps for tabular regression with of order ten inputs, and a smooth activation is preferred over ReLU because a discontinuous derivative can produce visible kinks in the predicted phase curves.
  - No dropout.
    - Don't really need redundant representation, and while it could be used for uncertainty estimations, that information comes from a deep ensemble.
    - Deep ensemble requires each member to be a well-trained deterministic function; dropout noise would confound the ensemble spread, bias each member toward underfitting, and make the calibration check meaningless.
  - No batch normalization.
    - Its running statistics are estimated on the training distribution and misbehave on inputs far from it, which is precisely the extrapolation regime that matters here.
    - Inputs and outputs are z-scored instead, with the scaling fitted on the training folds only.
    - As the Network will be rather small learning issues which BN solves shouldn't arise.
  - #TODO here there maybe should be some citations, even though it's all rules of thumb I've learned over time idk.
- *Loss.*
  - The reflection coefficients at the design frequency are the primary objective and are weighted more heavily than the auxiliary slope term:
  $ cal(L) = "MSE"_4 (bold(y), hat(bold(y))) + w_"slope" "MSE"(dot(phi), hat(dot(phi))) + lambda_"pass" "mean"("ReLU"(|hat(R)| - 1)^2) $
  - Because all targets are z-scored before the loss is evaluated, $w_"slope"$ is directly interpretable as the relative weight of the slope term, and a small value such as $0.1$ keeps it as a soft regulariser rather than letting a quantity measured in $"deg"\/"GHz"$ dominate.
  - The passivity term is zero whenever $|hat(R)| <= 1$ and therefore cannot distort well-behaved predictions;
     - It only acts where the model would otherwise predict gain, a failure mode an unconstrained regression can exhibit near resonance.
     - Maybe redundant, i don't think model will predict gain outside of couple first epochs. And maybe even there not.
  - $L_2$ regularisation is applied implicitly as decoupled weight decay in the AdamW optimizer rather than as a separate loss term, which is equivalent in effect but interacts better with the adaptive step size. Thus loss function above is only data loss.
- *Early stopping* on the validation loss, with each ensemble member allowed to stop at a different epoch.
  - The model is small, so checkpoints are cheap to retain.
- *Hyperparameters* are tuned with Optuna @Akiba2019, which uses a define-by-run search space and pruning of unpromising trials.
  - The search covers depth, width, activation, learning rate, weight decay, batch size and $w_"slope"$, the latter on a logarithmic scale because it spans two decades.
  - Dropout is excluded by design.
  - During hyperparameters tuning no less then 5-fold cross validation will be used to asses performance of the hyperparameters, since the dataset is not that large.
- *Sampling*
  - For additional training points uses a Sobol sequence rather than a full grid, to correctly sample in the resonance region.
  - TODO: This isn't really applicable for current task. I would need to automate sweep process to run sweeps with correct sampling. Now the dataset is just garbage, even though histograms don't look that bad.
- *Why not a sequence model.*
  - Predicting the whole phase curve over $a$ at once, for instance with a recurrent network, was considered and rejected.
  - There is no causality along $a$, so the ordering assumption is not physically motivated; an autoregressive error would compound at the resonance where the phase slope is steepest; and the design search requires point queries, which a sequence model can only answer by generating a full curve.
  - The curve structure is already exploited implicitly, since neighbouring values of $a$ give neighbouring feature vectors and therefore similar predictions.
  - In case frequency behavior would need to be analyzed better it would be interesting to use neural operators (Fourier NO, DeepONet).
- Every candidate the surrogate proposes is verified by a full CST simulation before it is accepted.
  - The surrogate therefore only needs to rank candidates correctly, not to be accurate in absolute terms.
  - #TODO? Automate the verification loop later, maybe since the model will hopefully be close enough we can just do a+ratio grid search near the solution and converge in idk 10 simulation runs.
    - Will be needed in the future, if there isn't mismatch between model and reality more then couple degree.
    - Maybe then there will be some trend that could be correct idk?

=== Uncertainty Quantification
- Two different uncertainties are needed, and they are not interchangeable.
  - *Generalisation error* answers how accurate the model is overall.
    - It is estimated by $k$-fold cross-validation: the data are split into $k = 5$ folds, the model is trained $k$ times with one fold held out each time, and the spread of the held-out error across folds gives the variance of the performance estimate.
      - Final model is trained on the whole dataset, k-fold gives Generalisation error intervals.
  - *Per-prediction uncertainty*
    - answers how far a single prediction can be trusted.
    - Cross-validation cannot supply this, because it says nothing about any individual input.
- For design work the second is the one that matters:
  - the surrogate has to indicate which regions of the parameter space it has not learned, so that unverified proposals are not trusted and new simulations are directed where they are most informative.
- The method used is a *deep ensemble*: $M = 5$ networks trained from independent random initializations with independently shuffled data ordering, so that the ensemble members differ only in their starting point and the order in which they see the same data.
  $ mu(bold(x)) = 1/M sum_(m=1)^M f_m (bold(x)), quad sigma^2 (bold(x)) = 1/M sum_(m=1)^M (f_m (bold(x)) - mu (bold(x)))^2 $
  This gives an epistemic uncertainty: it is small where the training data are dense and large where the model is extrapolating, which is exactly the behavior required for active learning. It is preferred over Monte-Carlo dropout, which is cheaper but tends to produce overconfident intervals, and over a variational Bayesian network, whose tuning cost is not justified at this scale. #TODO pick some random paper on deep ensemble and cite it.
- The uncertainty is propagated through the nonlinearity rather than approximated.
  - Since the design quantity is $Delta phi$, which is a function of all four predicted components, the ensemble spread is taken over $Delta phi$ computed from each member:
  $ sigma_(Delta phi) (bold(x)) = "std"_m [ angle(R_"minor"^((m)) dot R_"major"^((m))^* ) ] $
  rather than by linear propagation of the per-component variances.
- The intervals are validated by a *calibration* check:
  - predictions are binned by predicted $sigma$, and for each bin the fraction of true values falling within $plus.minus 1.96 sigma$ is compared with the nominal $95 thin %$.
  - Systematic under-coverage would indicate overconfident intervals and require recalibration before the uncertainty is used to guide sampling.

=== Physics-Informed Neural Networks
- A physics-informed neural network (PINN) embeds the residual of a governing differential equation in the training loss @Raissi2019:
  $ cal(L) = cal(L)_"data" + lambda cal(L)_"PDE" $
  where $cal(L)_"PDE"$ penalises violation of the PDE at collocation points, evaluated by differentiating the network output with respect to its spatial or temporal coordinates.
- *This formulation does not apply to the present problem.*
  - The network here maps design parameters to a response, $ (a, "ratio", epsilon_r, H) |-> bold(R) $.
  - There are no spatial coordinates in the input, so there is no differential operator to apply and $cal(L)_"PDE"$ is undefined.
  - Writing Maxwell's equations in terms of $d bold(R) \/ d a$ is not a physics residual.
- The distinction is definitional rather than a matter of degree: a model trained purely by supervised learning is not a PINN, regardless of how much physics enters its inputs. The loose reading of the original framework has blurred this.
- Two further properties of PINNs work against their use here.
  - They are formulated for a single instance of a PDE, that is one set of boundary conditions and material parameters, whereas the requirement is a map over a five-dimensional parameter space.
  - And their training is expensive and sensitive to architecture, sampling and optimization settings, which would be paid for no benefit.
- *What is adopted instead* is the approach used in electromagnetic surrogate modeling, where physical consistency comes from the prediction basis rather than from a PDE term.
  - #TODO @Jensen2026
  - For lossless periodic structures the constraint is imposed by projecting the output onto a manifold that enforces energy conservation @Prehn2026.
  - The analogue here is the pair of measures already described: predicting complex reflection coefficients instead of wrapped phase, and penalizing $|R| > 1$ in the loss.
- A neural operator, which does map between function spaces and generalizes across parameters where a PINN does not, would become relevant only if the model were extended from a single frequency to a full frequency sweep. It is not used at present.

== Dataset
=== Scope of the sweep
- The sweep spans five parameters: the cell size `P_ratio` (as a fraction of $lambda_0$), the relative permittivity `epsilon_r`, the pillar height `H_pillar`, the ellipse aspect ratio `ratio = a/b`, and the semi-major axis `a` that serves as the tuning variable.
- Most of the data were computed for `P_ratio = 0.4` at $epsilon_r = 4.5$ and $epsilon_r = 7.5$, the two nominal values bracketing the Zetamix material range.
  - These are nominal figures only; the printed permittivity has to be measured before any of it is trusted, and further simulations will follow that measurement, hopefully with proper sampling.
- A smaller set extends the coverage to $epsilon_r = 7$ and to the larger cell size $P_ratio = 0.5$, again at $epsilon_r = 4.5$ and $epsilon_r = 7.5$.
- The exact counts per combination are not reproduced in the prose, since they change whenever the sweep is extended. `coverage_stats.py --table-out` writes the current figures to a file, included here verbatim:

#align(center)[
  #raw(
    read("../simulations/data/statistics/dataset/counts.txt"),
    block: true,
    lang: "text",
  )
]

=== Structure of the data
- The configurations collapse into a few hundred distinct geometries, each swept along `a` at a fixed (P_ratio, epsilon_r, H_pillar, ratio).
  - Per-geometry sample counts: minimum 29, median 52, maximum 94.
- Distinct values swept per parameter:

#align(center)[
  #table(
    columns: 4,
    align: (left, center, center, left),
    stroke: none,
    inset: (x: 6pt, y: 4pt),
    [*Parameter*], [*Values*], [*Count*], [*Range or set*],
    [`P_ratio`], [2], [2], [0.4, 0.5],
    [`epsilon_r`], [3], [3], [4.5, 7, 7.5],
    [`H_pillar`], [28], [28], [2.2 mm to 12 mm],
    [`ratio`], [15], [15], [1.0 to 2.4],
  )
]

  #align(center)[
  #figure(
    image("../simulations/data/statistics/dataset/counts_summary.pdf", width: 46%),
    caption: [Valid samples per (P_ratio, epsilon_r) combination, after applying the 0.01 mm validity clearance. The two `P_ratio = 0.4` permittivities carry the bulk of the data; `P_ratio = 0.5` and `epsilon_r = 7` are represented by much smaller sets and act as coverage checks rather than training material.],
  )
]

- The height axis is the most densely sampled of the four fixed parameters, with 28 values between 2.2 mm and 12 mm.
  - Sampling is regular in 0.4 mm steps up to 5.4 mm, then finer between 5.4 mm and 7.5 mm where the resonance moves most rapidly with height, then coarser again.
  - Height range for each configuration was chosen based on the results of the preliminary study - only promising regions for given $epsilon_r$ were simulated.
- `ratio` is sampled at every tenth between 1.0 and 2.4, which gives a monotone trade between anisotropy and the achievable phase offset.
- `P_ratio` and `epsilon_r` carry the least coverage by design: they are fabrication choices rather than continuous design variables, so they are explored at a handful of discrete operating points instead of being swept.

=== Geometric validity
- Not every simulated configuration is physically realizable.
  - The ellipse major axis is rotated $45 degree$ relative to the array axes, so its axis-aligned bounding box has half-extent $sqrt((a^2 + b^2)\/2)$ with $b = a slash "ratio"$.
  - Requiring that box to stay inside the cell gives the largest usable semi-major axis
    $ a_max = P/2 dot sqrt(2)\/sqrt(1 + 1\/"ratio"^2) $
  - A larger `ratio` therefore permits a longer major axis, since the same elongation that lengthens the ellipse also shrinks its bounding box.
    - A sweep that shares one upper limit across several ratios consequently never reaches the geometric edge for the elongated configurations, or for some configurations computes unrealizable unit cells.
- Applying a validity clearance of 0.01 mm removes a few percent of the configurations; the surviving counts per combination are in the table above.
  - This clearance is purely a safeguard against CST approximation of elipse with some polygon, where I cannot be sure that the approximation didn't cross UC boundary, even with valid `a` and `b`.
  - It is deliberately much smaller than the 0.2 mm manufacturability clearance used when assessing printability, because a cell whose ellipse nearly touches the wall is still a valid design point and its response is worth having in the training set.
- Every geometry reaches the geometric edge, and the largest usable `a` differs between combinations because it is set by the elongation rather than shared across the sweep. The figure below shows the resulting counts:


#align(center)[
  #figure(
    image("../simulations/data/statistics/dataset/counts_summary.pdf", width: 62%),
    caption: [Valid sample counts and `a` coverage per (P_ratio, epsilon_r) combination, after applying the validity clearance. `a_max` differs between rows because it is set by the elongation: the longest ellipse that still fits the cell grows with `ratio`, and each combination contains a different mix of ratios.],
  )
]

=== Coverage of the tuning variable
- For a surrogate to learn the phase behavior it must see `a` distributed across the interval where the response changes, not clustered at one end.
  - The histograms below pool all ratios within a (P_ratio, epsilon_r) combination, since the question is how densely the tuning axis is covered for a given cell and permittivity, independently of which elongation produced each point.
- The two heavily sampled combinations, $epsilon_r = 4.5$ and $epsilon_r = 7.5$ at `P_ratio = 0.4`, cover the interval continuously from 0.4 mm to above 2.5 mm.
  - The histogram is not flat: the density falls toward large `a`, because the higher-ratio configurations reach the geometric limit earlier and contribute fewer points to the upper end.
  - This is a property of the geometry rather than of the sampling plan, and it is the reason the largest usable `a` differs between combinations.
- The $epsilon_r = 7$ set is narrower and covers fewer ratios, so its upper `a` range is truncated relative to the other 0.4 cells. It is adequate to check whether the permittivity trend interpolates between 4.5 and 7.5, but not to train across the full interval on its own.
- The `P_ratio = 0.5` cell is sampled at a single permittivity and a subset of ratios. It is a spot check on the larger cell rather than a coverage set.

#grid(
  columns: (1fr, 1fr),
  gutter: 10pt,
  figure(image("../simulations/data/statistics/dataset/a_hist_P0.4_er4.pdf", width: 100%), caption: [`a` coverage, `P_ratio` 0.4, $epsilon_r$ 4.]),
  figure(image("../simulations/data/statistics/dataset/a_hist_P0.4_er4.5.pdf", width: 100%), caption: [`a` coverage, `P_ratio` 0.4, $epsilon_r$ 4.5.]),
)

#grid(
  columns: (1fr, 1fr),
  gutter: 10pt,
  figure(image("../simulations/data/statistics/dataset/a_hist_P0.4_er5.pdf", width: 100%), caption: [`a` coverage, `P_ratio` 0.4, $epsilon_r$ 5.]),
  figure(image("../simulations/data/statistics/dataset/a_hist_P0.4_er6.pdf", width: 100%), caption: [`a` coverage, `P_ratio` 0.4, $epsilon_r$ 6]),
)


#grid(
  columns: (1fr, 1fr),
  gutter: 10pt,
  figure(image("../simulations/data/statistics/dataset/a_hist_P0.4_er7.pdf", width: 100%), caption: [`a` coverage, `P_ratio` 0.4, $epsilon_r$ 7.]),
  figure(image("../simulations/data/statistics/dataset/a_hist_P0.4_er7.5.pdf", width: 100%), caption: [`a` coverage, `P_ratio` 0.4, $epsilon_r$ 7.5.]),
)



=== Coverage of the aspect ratio
- `ratio` takes few discrete values, so the histograms place one bar per value rather than binning continuously. That makes the count at each elongation directly readable, which is what shows whether a combination was swept across the full anisotropy range or only at one end.

#grid(
  columns: (1fr, 1fr),
  gutter: 10pt,
  figure(image("../simulations/data/statistics/dataset/ratio_hist_P0.4_er4.pdf", width: 100%), caption: [`ratio` coverage, `P_ratio` 0.4, $epsilon_r$ 4.]),
  figure(image("../simulations/data/statistics/dataset/ratio_hist_P0.4_er4.5.pdf", width: 100%), caption: [`ratio` coverage, `P_ratio` 0.4, $epsilon_r$ 4.5.]),
)

#grid(
  columns: (1fr, 1fr),
  gutter: 10pt,
  figure(image("../simulations/data/statistics/dataset/ratio_hist_P0.4_er5.pdf", width: 100%), caption: [`ratio` coverage, `P_ratio` 0.4, $epsilon_r$ 5.]),
  figure(image("../simulations/data/statistics/dataset/ratio_hist_P0.4_er6.pdf", width: 100%), caption: [`ratio` coverage, `P_ratio` 0.4, $epsilon_r$ 6.]),
)
#grid(
  columns: (1fr, 1fr),
  gutter: 10pt,
  figure(image("../simulations/data/statistics/dataset/ratio_hist_P0.4_er7.pdf", width: 100%), caption: [`ratio` coverage, `P_ratio` 0.4, $epsilon_r$ 7.]),
  figure(image("../simulations/data/statistics/dataset/ratio_hist_P0.4_er7.5.pdf", width: 100%), caption: [`ratio` coverage, `P_ratio` 0.4, $epsilon_r$ 7.5.]),
)


=== Limitations of the dataset
- *Low `a` carries little design information.*
  - Below roughly 1.2 mm the phase difference between the two principal axes stays small, so those configurations cannot satisfy the quadrature condition and are of limited use beyond establishing the low-delay baseline.
  - Still that regions is sampled quite well.
- *The permittivity axis is represented at three nominal values only.*
  - The printed permittivity will differ from the nominal figure and will vary with infill.
  - So a measured value between 4.5 and 7.5 would fall in a gap where the surrogate is interpolating with no direct evidence.
- *`P_ratio` is sampled at two points.*
  - That is enough to detect a strong trend with cell size but not to fit a smooth dependence on it.
  - It's possible `P_ratio=0.5` will be removed anyway, if they won't contribute to the accuracy, since UC size of $0.4 lambda_0 $ is more premising anyway.
- *The sampling is not space-filling.* The `a` values within a geometry are regularly spaced, and the four fixed parameters are swept on a coarse grid rather than on a Sobol sequence.
  - For the current purpose this is acceptable, since the grid is denser in the resonance region than a generic space-filling design would be.
  - It does mean the dataset is not as good as it should be, and the uncertainty estimates should be read with that in mind.
  - Automating the sweep so that it can be driven by the surrogate's own uncertainty is the natural next step, and is what the Sobol sampling discussed above is intended for.

== Training

=== Dataset Splitting
- *The unit of splitting is the geometry, not the sample.*
  - Each row of the dataset is one value of the tuning variable `a`, belonging to one geometry. A geometry is the sweep along `a` at a fixed tuple $(P_"ratio", epsilon_r, H_"pillar", "ratio")$.
  - The dataset therefore has of order $40^4$ rows but only a few hundred geometries: the rows are strongly correlated within each sweep.
  - A sample-level split would place different `a` values of the same geometry on both sides of the split.
    - The model would then be evaluated on a curve it had already seen during training, differing only along one axis.
    - The resulting score would measure interpolation *inside a known configuration* rather than the ability to predict an unseen one.
  - All `a` values of a geometry therefore go to the same side, and the group key is the full fixed-parameter tuple.
  - This is the mechanism that prevents leakage.
- *Grouping and stratification do different jobs.*
  - Grouping removes the correlation-induced optimizm in the error estimate.
  - Stratification controls *how groups are distributed* across folds, so that each fold is compositionally similar to the others.
    - Fold-to-fold spread reflects the model rather than the accident of the split. (Given the nature of the dataset k-fold with $k=5$ doesn't suppress possibility of great split as on other problems).
    - It reduces the variance of the estimate, not its bias.
- *The strata are written by hand rather than derived from the parameter values.*
  - The natural stratification is on the $(P_"ratio", epsilon_r)$ cell, since these are fabrication choices rather than continuous design variables and they carry the least coverage by design.
  - However, two of the cells carry only about a dozen geometries each. Splitting them individually would leave roughly two geometries per validation fold, and the per-fold error would be dominated by which particular geometries happened to be held out rather than by the model.
  - Adjacent permittivities are therefore pooled into one stratum, which restores a workable group count. The current partition is

  #align(center)[
    #table(
      columns: 3,
      align: (center, center, left),
      stroke: none,
      inset: (x: 6pt, y: 4pt),
      [*Stratum*], [*Composition*], [*Note*],
      [`P0.4_er4`], [`P_ratio` 0.4, $epsilon_r$ 4], [-],
      [`P0.4_er4.5`], [`P_ratio` 0.4, $epsilon_r$ 4.5], [-],
      [`P0.4_er5`], [`P_ratio` 0.4, $epsilon_r$ 5], [-],
      [`P0.4_er6`], [`P_ratio` 0.4, $epsilon_r$ 6], [-],
      [`P0.4_er7`], [`P_ratio` 0.4, $epsilon_r$ 7], [-],
      [`P0.4_er7.5`], [`P_ratio` 0.4, $epsilon_r$ 7.5], [-],
    )
  ]

  - The trade is explicit: a pooled stratum is balanced in total size but not necessarily in composition, so a fold may receive more $epsilon_r = 5$ than $6$.
    - With a dozen geometries, balance matters more than per-cell exactness.
  - Grouping still uses the exact tuple, so pooling the strata introduces no leakage. Only the granularity of the fold assignment changes.
  - A sample that matches no stratum is reported and placed in a fallback stratum rather than silently absorbed, so a dataset containing an unexpected cell surfaces as a warning instead of a quiet misallocation.
- *Height is deliberately not stratified.*
  - There are many height values against only a few hundred geometries, which leaves too few groups per stratum to populate every fold.
  - The consequence is that every fold contains the heights the model is tested on, so the cross-validation estimate is a *best case with respect to height extrapolation*.
  - This is acceptable because the surrogate is queried at heights inside the simulated range, but it should be stated when the CV error is reported.
  - What could be advantageous with a larger dataset is Stratifying on ratios. Or insted of straifying on exact heights straify on some height bins.
- *The holdout is touched once.*
  - The data are divided into a training portion and a holdout, and the holdout is used only for the final evaluation after cross-validation and after the deep ensemble is trained.
  - Looking at it more than once turns it into a validation set, at which point its score stops being an estimate of generalisation error.
  - The split is therefore generated once, written to disk alongside the dataset, and treated as fixed thereafter. Both the holdout and the fold assignments record the seed, the grouping key and the strata used, so the partition is reproducible and auditable rather than an implicit consequence of the code.
- *The resonance filter is a modeling choice, not a data-quality one.*
  - The dataset carries a flag for whether the major-axis reflection has a notch inside the simulated band.
  - Such samples remain valid design points, but the phase slope is not a smooth function of geometry near a notch, so they are poor regression targets for the slope.
  - The filter is applied at split time rather than during dataset construction, so the full dataset stays intact on disk and the choice remains reversible.
  - This is distinct from the case of a resonance that sits inside the swept `a` range and is too coarsely sampled to resolve: such sweeps produce phase curves that are not merely noisy but *systematically wrong*, because the unwrapping locks onto the wrong branch. That is a data-quality failure rather than a modeling choice, and it was the reason one of the earlier cells was removed from the dataset rather than filtered.
  - Idea:
    - Data aren't filtered out at training - model needs to be able to somehow predict that the configuration will lead to resonance.
    - At design state we can compute $|R|$ and check it's value, even with large bias these predictions will probably have the $|R|$ should be small enough that resonance can detected.
    - Unfortunately from ensemble perforamce it's visible that even when the model has significant bias in the configurations with resonance the ensemble spread isn't necessary that larger.

=== Normalization
- Inputs and targets are z-scored before training, so that the loss operates on quantities of comparable scale and the optimizer does not have to reconcile a feature measured in millimetres with one that is a dimensionless ratio.
- *Z-scoring is a fit, not a fixed transformation.*
  - It estimates a mean and a standard deviation from data, so it is subject to the same leakage argument as any other fitted step. Even though the leakage here is fairly small and often just accepted.
  - Fitting on a set that includes validation rows encodes the location and spread of those rows in the coefficients.
     - The model never sees their labels, but every prediction it makes is shifted by knowledge of where those inputs lie.
  - The magnitude is small: a scaler is a two-parameter model fitted on hundreds of points, so the mean of a subset differs from the mean of the whole by roughly $sigma \/ sqrt(n)$.
  - It is nonetheless the same failure mode as leaking a feature-selection step, so it is avoided rather than tolerated.
- *Cross-validation and hyperparameter tuning.*
  - The scaling coefficients are computed separately for every split, from that split's training rows only, and applied to its validation rows.
  - They are therefore recomputed for every fold, since each fold has a different training set. The coefficients are not shared between folds.
  - The consequence is that a given physical error maps to slightly different scaled errors in different folds, so the mean cross-validation loss is a mixture over slightly different scalings. This is accepted, because the alternative — one scaler fitted across folds — reintroduces the leakage.
- *The deep ensemble and the final evaluation.*
  - The ensemble is trained on the entire training portion, so its scaling coefficients are computed once from that whole portion and then applied unchanged to the holdout.
  - The holdout was not part of the fit, so this is the same rule as for a fold: coefficients come from training data, never from evaluation data.
  - Every member of the ensemble uses the same coefficients, so the ensemble spread reflects the networks rather than differences in preprocessing.
- *Reported errors are converted back to physical units before comparison.*
  - The targets are z-scored, so a loss value is in standardised units. Phase errors quoted in degrees must be obtained by inverting the scaling first.
  - Since $Delta phi$ is a nonlinear function of all four predicted components, the ensemble spread is taken over $Delta phi$ computed per member in physical units, not in scaled space.

=== Training Duration and Early Stopping
- *Cross-validation uses early stopping, the ensemble does not.*
  - Each fold holds out part of its training portion, so the validation loss can be monitored and the weights snapshotted at the best epoch.
  - The ensemble has no such held-out set: its members train on the whole training portion, so there is nothing to monitor and early stopping is not available.
  - The ensemble therefore needs a fixed duration, and that duration is taken from what cross-validation measured rather than set by hand.

==== The stopping metric
- Patience is applied to a metric with the slope term removed,
  $ "stop_loss" = "MSE"_4 (bold(R)) + lambda_"pass" dot "passivity" $
  rather than to the full objective.
- The reason is that the slope term carries most of the total loss and most of its epoch-to-epoch noise, while being the least relevant component for the design task.
  - With $W_"slope" = 0.1$ and typical values $overline("cx") approx 0.002$, $overline("sl") approx 0.03$, the slope supplies roughly $60 %$ of the objective.
  - The slope is a derivative and therefore heavy-tailed, so its plateau is a noisy signal.
  - Patience applied to the full objective would therefore fire on a criterion that mostly measures the noisiest and least design-relevant quantity.
- The slope remains in the gradient during training; only the stopping decision ignores it. Passivity is retained in the stopping metric because a violation is a genuine model failure rather than noise.

==== The improvement threshold
- Two ways of expressing the threshold are implemented, selected by `EARLY_STOP_DELTA_MODE`.
  - *Absolute:* a fixed improvement in loss units. Simple, but the right value depends on the loss scale, which depends on the learning rate — and the learning rate is itself being searched.
    - A trial at $lr = 4 dot 10^(-3)$ oscillates with a larger amplitude than one at $lr = 2 dot 10^(-3)$, so a single threshold is necessarily strict for one and loose for the other.
  - *Relative:* a fraction of the current best loss, so numerator and denominator scale together and the learning-rate dependence largely cancels. This is the mode used.
- With `EARLY_STOP_REL_DELTA = 1e-5` and `EARLY_STOP_PATIENCE = 40`, a fold stops when the stopping metric has failed to improve by more than $10^(-5)$ of its best value for forty consecutive epochs.
- The result is a healthy distribution rather than one clustered at either the cap or the patience limit. For the winning trial the per-fold stopping epochs were $[329, 267, 369, 333, 310]$, that is min $267$, median $329$, max $369$ against a cap of $600$.
  - The spread across folds is expected: folds differ in composition and therefore in how long they take to converge.
  - It also means the stopping rule is engaging as intended rather than being suppressed by a threshold that is too small, or firing prematurely through one that is too large.

==== Deriving the ensemble duration
- The ensemble is trained for
  $ N_"ensemble" = "round"(N_"CV" dot m) $
  where $N_"CV"$ is a statistic of the winning trial's per-fold stopping epochs — min, median or max, selected by `ENSEMBLE_EPOCH_SELECT` — and $m$ is `ENSEMBLE_EPOCHS_MULTIPLIER`.
- The median is used, since the distribution is not bimodal and a median is not distorted by the single slowest fold.
- *The multiplier is an empirical correction, not a principled constant.*
  - If cross-validation and the ensemble were minimizing the same quantity on the same amount of data, $m = 1$ would be correct.
  - They are not. Cross-validation stops on an MSE in standardised space, and a mean of squared errors is dominated by the samples with the largest residuals — which are precisely the resonance-crossing configurations. Those plateau early.
  - The bulk of the samples, which are far better behaved, would keep improving for considerably longer. So the recorded $N_"CV"$ is close to the *MSE* optimum but short of the *MAE* optimum.
  - The multiplier compensates for that gap. It is best read as "how much longer than the MSE optimum the model must be trained before its typical error stops improving".

==== What the multiplier was set to, and why
- #INFO outdated information here
- Several values were tried on the same tuned architecture. The table reports the holdout metrics for each, and the spread of the final training losses across the ten members.

#align(center)[
  #table(
    columns: 8,
    align: center,
    stroke: none,
    inset: (x: 5pt, y: 4pt),
    [*m*], [*MAE* $phi$], [*RMS* $phi$], [*MAE* $Delta phi$], [*RMS* $Delta phi$], [*z*], [*cov*], [*train loss spread*],
    [1.2], [0.61], [1.13], [0.43], [1.06], [2.52], [61 %], [0.00212],
    [1.3], [0.45], [1.03], [0.37], [1.04], [2.14], [87 %], [0.00238],
    [*1.4*], [*0.38*], [*1.01*], [*0.40*], [*1.08*], [*2.18*], [*88 %*], [*0.00287*],
    [1.5], [0.46], [1.03], [0.40], [1.05], [2.23], [84 %], [0.00140],
    [1.7], [0.50], [1.00], [0.39], [1.04], [1.81], [82 %], [0.00184],
  )
]

- *The MAE improves while the RMS does not, and that is the informative part.*
  - From $m = 1.2$ to $m = 1.4$ the mean absolute phase error falls by $38 %$, from $0.61 degree$ to $0.38 degree$, while the RMS stays within $1.00$–$1.13 degree$ across all five runs.
  - If the model were simply under-trained, both would improve together. Their divergence means the bulk of the samples is still improving while the worst samples are not: the error is being redistributed rather than reduced uniformly.
  - The per-stratum figures confirm this. At $m = 1.4$ the $epsilon_r = 4.5$ cell has MAE $0.32 degree$ against RMS $0.45 degree$, a ratio close to the $1.25$ of a Gaussian. The $epsilon_r = 7.5$ cell has MAE $0.58 degree$ against RMS $1.68 degree$, a ratio of $2.9$ and therefore dominated by outliers. The hard cells are unaffected by training longer; the easy ones are not.
- *Why $1.4$ was chosen, and why the choice is not load-bearing.*
  - $1.4$ gives the best mean absolute error and the highest coverage, and its training-loss spread across members is mid-range rather than the smallest or largest.
  - $1.3$ and $1.5$ are within $0.08 degree$ on MAE and within three percentage points on coverage. The three are effectively equivalent for the design task, so the value is a defensible plateau choice rather than a sharp optimum.
  - $1.2$ is measurably worse, which is the under-training the multiplier exists to correct.
  - $1.7$ shows the first signs of the opposite problem: the smallest member training loss improves while the largest gets worse, so the members are beginning to diverge through over-fitting rather than through data variation.
- *A caveat on how the value was selected.*
  - The multipliers were compared on the holdout, which strictly converts it into a validation set and makes the reported figures for the chosen value mildly optimiztic.
  - The clean alternative would be to select the multiplier from the cross-validation folds, by tracking a robust statistic of the per-sample error there and finding where it peaks.
  - Given that $1.3$, $1.4$ and $1.5$ are indistinguishable within noise, the practical consequence is small, but the holdout was consulted more than once and that should be stated rather than implied.

== Ensemble design
- Number of models in the ensemble was set at 10, the sample standard deviation from M members carries a relative error of @Walpolec2002
$
sigma_M = (sigma)/(sqrt(2(M-1)))
$
At $M=5$ there error on sigma is 35% for $M=10$ is just 24%. Still it cannot be viewed as exact standard deviation we would get from e.g. Gaussian Process based surrogate model. However the final value is proportional to the correct confidence interval.
- Different options for creating the ensemble were considered.
  1. *Reordering* -- whole dataset is used for all ensemble members, just data are fed in different order during the training process. Confidence intervals will probably be overly positive.
  2. *Bootstrap* -- conventional method how ensembles are created. From dataset size of $N$ a new dataset is created also of size $N$. Distinction being at random some datapoints can be present multiple times, while some can be left out. Problem is that the number of unique configurations (`P_ratio` + `epsilon_r` + `ratio` + `height`) isn't that large -- only couple hundreds. This is suboptimal for bootstrap -- the training sets in each bootstrap would be quite small.
  3. *Subsamples* -- Similar approach to K-fold used in CV -- A new smaller datasets are created from the original dataset - 80 % of samples are chosen at random for each one.


=== Model Performance
- The ensemble was trained on the training portion and evaluated once on the holdout, which played no part in tuning, in the choice of architecture, or in the scaling coefficients.
- The measured figures are not reproduced in the prose, because they change whenever the dataset, the architecture or the hyperparameters change and a document should not have to be edited for that. The evaluation writes two reports next to the dataset, included here verbatim. The short one covers the overall figures and the per-stratum breakdown; the full one adds the per-ratio detail and the calibration table.

#align(center)[
  #set text(size: 8pt)
  #raw(
    read("../simulations/data/statistics/model/eval_report_full.txt"),
    block: true,
    lang: "text",
  )
]

- *What the statistics mean.*
  - Both *MAE* and *RMS* are reported for each of the two phase quantities.
    - MAE is the intuitive typical error, while RMS weights large errors quadratically.
    - The latter is what matters for a design decision, since a single badly mispredicted element can send the search to the wrong geometry even when the typical element is accurate.
  - The *spread* columns are the ensemble disagreement at a fixed input. This is the uncertainty of one member, not of the ensemble mean, and it is discussed separately below.
  - *z* is the calibration ratio: the RMS error divided by the spread expected of the ensemble mean. It has an expected value of one for a calibrated ensemble.
  - *cov* is the fraction of samples whose phase error falls inside the interval the spread claims. 95~% is calibrated; well below means the spread understates the error.
- *The spread computed a circular standard deviation, not a linear one.*
  - The phase and the inter-axis offset are both wrapped angles. A linear standard deviation is only meaningful for angles that share a branch: two members predicting $+179 degree$ and $-179 degree$ differ by $2 degree$ in reality, but the ordinary standard deviation reports $358 degree$.
  - Because the phase sweeps the full circle as `a` varies, some fraction of any group necessarily sits near the wrap point. Those samples dominate an RMS aggregate, so a small affected fraction is enough to corrupt the whole group: five percent of samples at $180 degree$ among the rest at $2 degree$ already gives about $40 degree$ of apparent spread.
  - The circular standard deviation is branch independent. It is derived from the mean resultant length $R$ of the member unit vectors,
    $ sigma = sqrt(-2 ln R), quad R = |1/M sum_(m=1)^M e^(j phi_m)| $
    and reduces to the ordinary standard deviation for small spreads, which is the regime expected here.
  - This matters because the inflation is not uniform. It is largest where the true spread is smallest and the angle happens to sit near the wrap point, so a linear statistic both overstates the uncertainty and distorts its distribution across the domain.
  - The error columns are unaffected, since they are computed from the mean prediction, which is averaged in the complex plane before the phase is extracted.
- *The ensemble spread describes a single member, not the ensemble mean.*
  - The error is computed from the *mean* of the $M$ members. The spread is the standard deviation *across* the members at a fixed input, which is the uncertainty of one member.
  - Averaging $M$ roughly independent predictions reduces the scatter about the truth by $sqrt(M)$. With $M = 10$ the mean should therefore sit about $sigma \/ sqrt(M) approx 0.32 sigma$ from the truth.
  - The calibration ratio and coverage are accordingly computed against $sigma \/ sqrt(M)$, the expected spread of the mean, rather than against $sigma$. Comparing the error directly with $sigma$ would make a correctly behaving ensemble look conservative by a factor of $sqrt(M)$.
  - The members are not fully independent, since at $80 %$ geometry coverage two of them share about $64 %$ of their training geometries. The effective $M$ is therefore smaller than the nominal one, so the true reduction lies between $1$ and $sqrt(M)$; the spread remains an upper bound on the error of the mean rather than an estimate of it.
  - That the standard deviation of a bootstrap ensemble is not a calibrated prediction uncertainty, although it correlates with it and can be calibrated afterwards, is documented by @Hirsch2022. That deep ensembles do not necessarily improve calibration, and depend on subtle trade-offs, is shown by @Rahaman2021.

=== Interpretation of Surrogate Statistics
- The phase error is smallest at low `a` and grows toward the largest values
  - So extrapolation toward the edge of the swept interval is weaker than interpolation in the middle.
  - Per histogram in the dataset sections it's clear that the number of samples at the maximal values of a drops of dramatically.
  - Only high ratios are able to reach high values of `a`.
- Some configurations perform markedly worse
  -  What extremely polutes the results is configuration $"ratio" = 1$.
    - Especially at $epsilon_r = 4.5$ delivers one of the worst results. It's hard to pinpoint exact cause.
    - This probably stems from the nature of what the dataset -- `ratio=1` configuration was used originally to map out promising regions of height which could be used for future design.
    - Therefore, there are runs with relatively low count of samples and in heigh ranges where very few configurations were run.
    - As `ratio=1` isn't interesting at all for the final design questionable perforamce here isn't really relevant and the datapoints at `ratio=1` are only used to provide an edge case for the model - so that low aspect ratio configurations will be functional - which as we can see is the case.
    - When including `ratio=1` in evaluation the model will also have extremely large RMS at the top edge of `a` interval - over 10 degrees.
    - Thus all of these configurations were removed from the statistics.
  -  Anomalous perforamce of $epsilon_r = 7.5$ for `ratio=1.6` and `ratio=2.1`
    - This points to a different problem and that is issue of the evaluation itself, respectively limits of the test dataset.
    - For many configuration at $epsilon_r = 7.5$ there is a resonance within plausible range of `a` - as the sampling isn't necessarily that large the prediction fails on these.
    - Looking at histograms of distribution of samples across different ratios it's apparent that ratios 1.5 and 1.6 share roughly the same number of samples - however in the test set 1.6 is overrepresented, while 1.5 is underrepresented.
    - Thus it's possible that for 1.6 and 2.1 ratios in the dataset ended a unfavorable configurations with undersampled resonances which the model doesn't capture. While for 1.5 ratio the configuration that ended up in the dataset was one of lower height with rather shallow resonance.
    - Therefore, all results for $epsilon_r=7.5$ should be taken with a grain of salt. The model will not struggle just on the two ratios above.
- *Where the spread grows, the error follows.*
  - Beyond roughly $2$~mm of `a`, corresponding to the more elongated cells, the spread increases sharply. This is the intended behavior: those configurations are closer to resonance, the phase is steeper there, and the members disagree more.
  - For the inter-axis offset the error and the spread follow the same trend across the whole range, which is what makes the spread usable as a relative guide.
  - For the absolute phase the two diverge at the largest `a`: the spread grows faster than the error.
    - That is consistent with the members differing in where they place the resonance.
    - Combination of two factors -- resonance is closer the closer to the edge of the `a` interval one is, and also as its' the edge of the interval with limited amount of samples the models start to extrapolate.
    - MAE is quite good, however RMS quite closely copies the spread trend.
    - There is a peak at around 2.3 - hard to explain, nothing in the dataset points that there should be problem specifically at this place. Could be combination of mutliple things - it's a `a` value achievable by quite a few ratios, but the results differ widely for different ratios. While lower `a` values have much fewer samples so it A) depends what runs end up in the test dataset B) the samples are just for 1 or 2 ratio configurations.
  - The calibration is weakest in the elongated, high-permittivity corner, closest to resonance: that is where the spread most understates the error, and where a prediction is most likely to be confidently wrong.
- *What is problematic:* in these regions the ensemble spread isn't significantly larger. Ensembles start to diverge only at the edges of dataset where they don't agree how to extrapolate between data. When it comes to interpolation they deliver roughly same results even if bias is very large.


#align(center)[
  #figure(
    image("../simulations/data/statistics/model/plot_error_vs_ratio.pdf", width: 82%),
    caption: [Surrogate model perforamce in relation to `a/b ratio` computed per starta],
  )
]

#align(center)[
  #figure(
    image("../simulations/data/statistics/model/plot_phi_vs_a.pdf", width: 82%),
    caption: [Surrogate model perforamce in relation to `a` computed per starta],
  )
]


#pagebreak()


= Unit Cell Design Selection

The previous section produced a surrogate that is accurate to roughly a degree on the reflected phase.
That accuracy is necessary but not sufficient: an array is not built from one cell, it is built from a few thousand cells whose reflected phases must tile the full $360 degree$ range, and each of those cells has to remain a $90 degree$ polarization converter once it is printed slightly wrong.
The design problem is therefore not "find a geometry with phase $phi$", which the surrogate answers directly, but "find a small set of pillar heights whose achievable phases together cover the circle, and for each phase pick the geometry that is both well characterised and robust".

This section describes the sweep that answers that question.
It is deliberately an enumeration rather than an optimisation: once the surrogate exists, evaluating the whole $(a, "ratio", H)$ volume costs minutes, and enumerating it removes the need to guess a starting point or to trust a local gradient.
The result of the sweep is not a design but a *design space*: a map of which geometries are usable, which heights are worth building, and which cell to pick for any required phase.
The inverse design described in the next section then takes individual cells from that map and refines them against full-wave simulation.

== The Design Space Grid

- *The grid is computed once, densely, and cached to disk.*
  - The lateral period is fixed by the array architecture: `P = P_ratio * lambda_0` with `P_ratio = 0.4` and `lambda_0` the free-space wavelength at the centre frequency.
    - A denser lattice pushes grating lobes towards the visible region, a sparser one makes the cell itself electrically large; the chosen ratio is the standard compromise for a printed reflectarray.
  - Within one period the geometry is fully described by three numbers: the major semi-axis `a`, the axis ratio `"ratio" = a/b`, and the pillar height `H`.
    - The ellipse is rotated by $45 degree$ with respect to the incident linear polarization, so neither principal axis is aligned with the feed; this is what makes the cell a polarization converter rather than a phase shifter.
  - The sweep covers `a` from `A_min` to `A_max` in steps of `A_step`, `"ratio"` from `RATIO_MIN` to `RATIO_MAX` in steps of `RATIO_STEP`, and every height in a discrete list.
  - The volume is roughly $10^6$ points, each evaluated by all members of the deep ensemble.
    - This is the only expensive step in the whole selection pipeline, which is why it is cached and why every later stage reads the same file.

- *The ratio axis is parameterised by `ratio`, not by `b`.*
  - `b` follows as `B = A / R` on the mesh, so the two lateral axes are independent in the way the physics is independent: `a` sets roughly where on the resonance the cell sits, `"ratio"` sets how strongly the two polarizations are split.
  - A grid uniform in `b` would crowd the physically interesting high-anisotropy region, because a small `b` is where the polarization conversion happens and where the phase difference changes fastest.

- *Two rules decide which points exist at all.*
  - The minor semi-axis must stay above `B_min`, so the pillar never degenerates into a thin fin that neither the printer nor the mesh can resolve.
  - The ellipse must fit inside the square period with a clearance margin.
    - A $45 degree$ rotated ellipse has an axis-aligned bounding box of half-extent $sqrt((a^2 + b^2) / 2)$, symmetric in both directions, so a single inequality checks both axes:
      $ sqrt((a^2 + b^2) / 2) <= P/2 - "clearance" $
    - This rule is shared with the dataset generation.
      If the two disagreed, the grid would ask the surrogate for geometries it was never trained on.

- *Heights are not restricted to the simulated values.*
  - The model interpolates smoothly in `H`, so the height list is generated across the simulated range widened by two asymmetric margins: `H_extrapolate_below` at the bottom and `H_extrapolate_above` at the top.
  - The asymmetry is deliberate, and the lower margin is currently *negative* — the very low pillars are cut from the search rather than extended into it.
    - Below the first resonance the pillar is electrically short and its response varies slowly, so the extra heights add little phase range while doubling the number of heights the covering has to consider.
    - Above the highest simulated height the pillar approaches half-wave resonance, where the response turns steep; there the margin is positive but small, half a millimetre, because the model extrapolates least reliably exactly where the derivative is largest.
  - The list is generated as integer multiples of `LAYER_HEIGHT_MM`, because a height that is not a whole number of print layers is not a design option regardless of how well it performs.
  - The consequence is that the searched height set is much denser than the simulated one, and the coverage stage routinely selects heights that were never simulated.
    That is intentional: the question is which heights *work*, not which ones happened to be in the dataset.

- *Invalid points are stored as NaN rather than dropped.*
  - Keeping the array rectangular means a point's neighbours in the array are its neighbours in the parameter space, which is what makes the finite differences described below a one-line operation.
  - Every downstream stage masks on `isfinite`, so a NaN never silently enters a statistic.

== Sensitivity to Manufacturing Error

The grid gives the nominal response of every geometry.
What the design needs next is the derivative of that response with respect to the two numbers the printer actually controls, the semi-axes `a` and `b`.

- *The quantity that matters is the offset between the axes, not the absolute phase.*
  - An error that shifts both principal phases equally leaves $Delta phi$ untouched and only costs gain; a *differential* shift is what destroys the circular polarization.
  - Both quantities are nevertheless tracked, because the absolute phase also has to be right: an error there displaces the beam and degrades the aperture efficiency.
  - They enter with different budgets — `SENS_PHI_MAX` degrees of phase shift are tolerated, `SENS_DPHI_MAX` degrees of axial-ratio degradation are not.

- *Differencing is done in $(a, b)$ space, not in $(a, "ratio")$ space.*
  - The printer produces semi-axes.
    A tolerance stated on `"ratio"` would mix the two axis tolerances with weights that depend on the operating point, so a cell at low ratio and a cell at high ratio would be judged against different physical errors while appearing to share one threshold.
  - The grid is laid out over `"ratio"`, so a chain rule is needed to convert. With `b = a / "ratio"` at fixed `a`:
    $ (partial b)/(partial "ratio") = -a / "ratio"^2 quad ==> quad partial/(partial b) = partial/(partial "ratio") dot (-"ratio"^2 / a) $
  - The factor is evaluated elementwise on the mesh, since it depends on both coordinates, and is applied to the ratio-axis difference to obtain the derivative with respect to `b`.
  - Note that the `a`-axis difference is strictly a derivative at constant `"ratio"`, not at constant `b`; in the regime where both partials share a sign the two differ only by a factor of order one, and the substitution errs on the conservative side.

- *The phase must be unwrapped before it can be differentiated, and this is the fragile part.*
  - The stored phase is wrapped to $[0, 360 degree)$, so a naive difference across the branch cut returns a jump of nearly $360 degree$ that has nothing to do with the geometry.
  - Unwrapping is therefore applied along the differencing axis only, before the central difference, and the result is a continuous phase surface.
  - A single NaN in a row would propagate through a plain cumulative unwrap and destroy every value after it, so the unwrap is masked: it breaks at NaN, restarts after it, and leaves the invalid entries invalid.
  - The two axes need *separate* unwraps.
    - Unwrapping along the ratio axis adds multiples of $360 degree$ that vary with `a`; reusing that surface for the `a`-axis difference injects artificial $360 degree$ steps along `a`.
    - Each derivative is consequently built from its own unwrapped copy of the field.

- *The step size trades truncation error against numerical noise.*
  - The central difference spans `2 * SENSITIVITY_STEP_CELLS` grid cells, so the stencil is wide enough that float32 round-off in the stored phase does not dominate.
  - Widening it further smooths over the resonance, where the phase changes fastest and the derivative is largest — exactly where the answer matters.
  - The convergence report resolves this empirically: it recomputes the sensitivities for a sequence of step widths and prints the median, the 95th percentile and the maximum.
    - A statistic that is stable with the step is resolved.
    - A maximum that falls roughly as $1\/"step"$ is an unwrap artefact.
    - A maximum that falls faster than that means the resonance is narrower than the stencil, and the reported value is a bound rather than an estimate.

- *The two partials are combined as a worst case, not as a sum.*
  - The quantity that constrains the design is the phase change produced by a *common* bias: the printer is off by some amount $delta$ and both semi-axes move by up to $delta$ in either direction, independently.
  - The largest change over that box is therefore
    $ "grad" = abs(partial phi \/ partial a) + abs(partial phi \/ partial b) $
    and the sensitivity at an assumed bias $Delta$ is $ "sens" = "grad" dot Delta $.
  - Both partials are physically of the same sign, so in the worst case the two contributions add rather than cancel; the absolute values make that explicit and also cover the opposite case correctly.
  - This is the harsher of the two possible readings.
    The looser reading, $Delta \/ abs(partial phi \/ partial a + partial phi \/ partial b)$, would let one axis grow while the other shrinks and still pass; the implemented form guarantees that *every* corner of the bias box stays inside the limit.

- *What is stored is the tolerated bias, not the sensitivity.*
  - Sensitivity is linear in the bias, so storing the sensitivity at one assumed bias is equivalent to storing the whole family — but only up to a division.
    The division is done once, at build time:
    $ "bias_tol" = min( "SENS_DPHI_MAX" / "grad"_(Delta phi), "SENS_PHI_MAX" / "grad"_phi ) $
  - The result is in millimetres and answers the question the design actually asks: *how wrong may this cell be printed before it stops working?*
  - Two consequences follow.
    - The floor `BIAS_TOL_MIN_MM` can be re-thresholded without recomputing anything, which is what makes the robustness sweep below cheap.
    - The quantity is directly comparable between cells and between heights, whereas a sensitivity is only comparable at a fixed assumed bias.
  - Where either gradient vanishes the tolerance is infinite; that is correct — a stationary point is immune to first-order error — but such points are still subject to the magnitude floor, because a cell sitting on a shallow resonance typically reflects poorly.

- *Two further guards are stored alongside.*
  - The derivative of the absolute phase with respect to `a` is kept as `slope_da`.
    - It doubles as a resonance detector: a cell whose phase moves by hundreds of degrees per millimetre is one whose response is dominated by a sharp feature, and a small geometric error there produces a large, poorly predicted phase error.
  - A random component is estimated by differencing the *individual ensemble members* rather than the mean, giving the scatter of the sensitivity itself.
    - This is an approximation — the grid stores only the ensemble mean and its spread, so the two endpoint spreads are treated as independent, which slightly overestimates the result in the safe direction.
    - It is reported for information; the systematic term is the one that constrains the design, because a systematic bias does not average down over an array while random scatter does, falling as $1 \/ sqrt(N)$ with $N$ elements.

Both error sources are worth looking at spatially, because they are not distributed uniformly over the design space.
@fig_uc_sensitivity first traces the two numbers along the tuning variable `a`, reduced over ratio by taking the median, with one curve per height.
The left panel is the tolerated bias in micrometres, which reads directly against a number a printer can be asked for; it is plotted on a logarithmic axis because the interesting range spans decades, and the floor is drawn as a lower bound rather than a ceiling because larger is better.
The right panel is the phase sensitivity in degrees at the assumed bias, which is the quantity the `SENS_PHI_MAX` limit is stated against.
Plotting the derivative instead would have been misleading: two hundred degrees per millimetre reads as alarming, yet at ten micrometres it is two degrees of actual shift, which passes comfortably.
The comparison the figure is there to support is between the two panels — where the offset is much flatter than the phase, a steep region costs gain but preserves polarization, and is usable.

#align(center)[
  #figure(
    image("../simulations/data/statistics/uc/uc_sensitivity.pdf", width: 100%),
    caption: [Tolerated bias and phase sensitivity along the tuning variable, one curve per height. In the left panel higher is better; in the right panel lower is better.],
  ) <fig_uc_sensitivity>
]

@fig_uc_uncertainty shows them side by side at the median height.
The left panel is the ensemble spread on $Delta phi$, masked only by validity: bright regions are where the model is extrapolating and where additional full-wave simulations would buy something.
The right panel is the change in $Delta phi$ produced by the assumed $10$ micrometre bias, restricted to cells that actually deliver $Delta phi = 90 degree$ — a cell that does not convert is not a candidate, so its tolerance is irrelevant — with the colour scale pinned at `SENS_DPHI_MAX_DEG` so that anything reading near the top of the scale fails.
Both panels are error magnitudes, so in both of them bright is bad.

#align(center)[
  #figure(
    image("../simulations/data/statistics/uc/uc_uncertainty.pdf", width: 100%),
    caption: [Model spread and printer sensitivity across the design space, at the median height. Both panels show error magnitudes; bright is bad in both.],
  ) <fig_uc_uncertainty>
]

The same comparison is made along the ratio axis in @fig_uc_sensitivity_ratio, again one curve per height.
Sensitivity rises with elongation for a purely geometric reason: `b = a / "ratio"`, so a fixed absolute printer tolerance is a larger *relative* change in the minor axis, and the minor axis is where the anisotropy is set.
This is the mechanism that makes elongated cells fragile, and it is not a model artefact.
It also explains why the tolerated bias does not simply improve as the ratio grows, even though $Delta phi = 90 degree$ becomes easier to reach there.

#align(center)[
  #figure(
    image("../simulations/data/statistics/uc/uc_sensitivity_vs_ratio.pdf", width: 92%),
    caption: [Tolerated bias and phase sensitivity against elongation, one curve per height. Higher tolerated bias is better; lower phase sensitivity is better.],
  ) <fig_uc_sensitivity_ratio>
]

== Phase Coverage

With a tolerance attached to every point, the grid can be read one height at a time and the question becomes: *what range of reflected phase can this height deliver, using only cells that pass every criterion?*

- *The filters are applied cumulatively, as a funnel.*
  - A point survives in order: it is finite; its $Delta phi$ is within `DPHI_TOL_DEG` of $90 degree$; its ensemble uncertainty on $Delta phi$ is below `SIGMA_DPHI_MAX_DEG`; its tolerated bias is above the current floor; its phase slope is below `SLOPE_MAX_DEG_PER_MM`; and both reflection magnitudes are above `MAG_FLOOR`.
  - Cumulative rather than independent, so the reported counts answer "how many points survive *up to* this criterion", which is what makes the funnel readable.
    The last mask is the set of usable points; the earlier masks are diagnostics.
  - The order encodes priority.
    Polarization comes before robustness: a cell that does not convert is not a design option however stable it is.
  - The $Delta phi$ test is the one that fixes the handedness.
    - $Delta phi$ is stored wrapped into $[0, 360 degree)$, so a conversion of $-90 degree$ appears as $270 degree$ and is rejected.
    - The convention $phi_"minor" = phi_"major" + 90 degree$ therefore selects one circular polarization sense implicitly, and the array can only be designed for that sense.

- *Coverage is reported as intervals, not as a range.*
  - A range hides gaps: a height that delivers $20 degree$ to $340 degree$ with a hole in the middle has the same range as one that is continuous, and the two are not remotely equivalent for array synthesis.
  - The surviving points are sorted by phase and split wherever the gap between consecutive values exceeds a threshold derived from the grid itself — four times the median spacing, with a floor of half a degree.
    - Deriving the threshold rather than fixing it keeps the result meaningful as the grid resolution changes.
  - The branch cut is handled by testing the *wrap gap* — the distance from the last value back round to the first — rather than the two ends of the sorted array.
    If that gap is small the coverage genuinely straddles $0 degree$ and the interval is marked as wrapping.

- *Each interval records why it ended.*
  - The cause is either a physics limit — the tolerance floor, the magnitude floor, the slope ceiling — or a data limit — the edge of the grid, or a run of model uncertainty.
  - The distinction is the diagnostic value of the whole exercise: a gap caused by the tolerance floor says the cell cannot be built reliably, while a gap caused by the grid edge says the search was not extended far enough, and the two call for completely different responses.

The result of the whole funnel is easiest to read as a picture.
@fig_uc_coverage draws one row per searched height and, on it, the intervals that height can serve using only points that survived every filter.
The figure is the object the covering algorithm operates on: the selection problem is exactly the problem of choosing the fewest rows whose bars together span the horizontal axis.

#align(center)[
  #figure(
    image("../simulations/data/statistics/uc/uc_coverage.pdf", width: 92%),
    caption: [Achievable reflected phase per pillar height, after all filters. Gaps are as informative as the bars.],
  ) <fig_uc_coverage>
]

== Covering the Phase Range

A single height rarely covers the full circle, so the design needs a *set* of heights whose intervals together span $360 degree$.

- *The covering is greedy, and greedy is optimal here.*
  - Starting from a frontier, among the unused heights whose intervals reach the frontier, take the one that extends furthest.
    For interval covering from a fixed start this is provably optimal, so the heuristic is exact rather than approximate.
  - Ties are broken by the summed tolerated bias of the chosen bands, so among equally short solutions the more robust one wins.

- *The start itself is searched, because phase is a circle.*
  - Insisting that coverage begin at $0 degree$ would report zero coverage whenever the achievable band happens to sit away from the branch cut — a property of the coordinate choice, not of the design.
  - The search therefore runs from every interval lower bound and keeps the solution covering the most.
    An optimal covering can always be shifted so that it begins at one of those bounds, so no finer sampling of the circle is needed.

- *Candidate solutions are ranked by what they achieve, then by how close they are to a flat array.*
  - The order is: complete coverage first; then the covered width; then the *height span*, smallest first; then the number of heights; then the total sensitivity.
  - Coverage comes first so that an empty selection cannot win by requiring no heights at all.
  - The span is ranked above the count, and this is the subtle point.
    - Two heights $0.2$ mm apart give a nearly flat surface, which is what a uniform-height architecture is chosen for; two heights $5$ mm apart give a genuinely stepped one.
    - Counting heights cannot tell those apart, and the count is the quantity the thesis cares about least.
  - The span also serves as a proxy for something physical.
    - The phase response is not monotonic in height: it sweeps through a resonance, falls back, and sweeps through a second one, with a dead band between them.
    - Heights drawn from opposite sides of that dead band do not merely make the surface stepped, they put neighbouring elements in qualitatively different electromagnetic regimes, and the array stops behaving like a single surface.
    - Minimising the span keeps the selection inside one regime.

- *Robustness is then tested by sweeping the floor.*
  - The tolerated-bias floor is the one free parameter with a real physical meaning — it is a statement about the printer — and its value is not known in advance.
  - Raising the floor and re-running the covering shows how much of the phase range survives at each assumed printer accuracy, which converts an absolute claim into a curve.
  - For each height the table labels the binding limit as either *printer* or *physics*, depending on whether the achieved tolerance is pinned at the floor or set by the gradient itself.
    A height limited by physics cannot be improved by a better printer, and that is a different finding from one limited by the floor.

- *Per-height and per-phase-band tables close the loop.*
  - The per-height table reports the minimum and median tolerated bias among the points each height contributes, so a height that is doing useful coverage but only through fragile cells is visible.
  - The phase-margin table bins the covered range and reports, for each bin, the best available tolerated bias.
    This is the table the fabrication decision actually reads: it says which parts of the phase range are comfortable and which are being held up by the least robust cells in the selection.

== The Lookup Table

The selection fixes *which heights to use*; the lookup table fixes *which geometry to use at each height for each required phase*.

- *One row per phase step, across the whole height set.*
  - Targets are taken on a `PHASE_BIN_DEG` grid over $[0, 360 degree)$.
  - Each target is served by whichever of the chosen heights can deliver it, within half a phase step.
    Where more than one can, the candidate ranking decides, so the table prefers the better cell rather than the first one encountered.
  - The candidate pool is exactly the set that passed every filter in the coverage stage, so the table can only ever offer geometries the coverage analysis already considered usable.

- *The ranking is lexicographic, with the uncertainty quantised.*
  - Order of preference: lowest ensemble uncertainty on $Delta phi$; then the largest tolerated bias.
  - Lexicographic rather than weighted, because the criteria are not comparable quantities and any weighting between them would be arbitrary.
  - The quantisation is what makes the second criterion reachable.
    - Ensemble uncertainty is a continuous quantity, so two candidates essentially never tie on it, and a raw lexicographic comparison would let the first criterion decide every single case.
    - Rounding it into bins of `SIGMA_BIN_DEG` states a tolerance explicitly: anything inside one bin is treated as equally well characterised, and the printer tolerance breaks the tie.
    - This is the right priority. Ensemble spread is a statement about how well a cell has been *characterised*; tolerated bias is a statement about whether it *survives being built*, and the second is what breaks a manufactured array.
  - The bin boundary is a hard edge — a cell at the top of one bin and a cell at the bottom of the next are treated as strictly ordered even though their uncertainties differ negligibly.
    The bin width is chosen so that the discontinuity is smaller than the model error it quantises.

- *Reflection magnitude is recorded but not ranked on.*
  - It is reported in the table for audit, but it does not steer the selection.
  - A magnitude floor already removes the cells that reflect poorly; among the survivors the differences are small, and ranking on them would reintroduce exactly the continuity problem the binning was introduced to solve.
  - The trade-off is accepted knowingly: a slightly lower magnitude costs aperture efficiency, which is recoverable by a larger array, while a fragile cell corrupts the polarization across its whole footprint, which is not.

The table's quality is therefore a function of the target phase, and @fig_uc_lookup plots it that way: the uncertainty of the selected cell, its tolerated bias, and how many candidates were competing for the slot, each against the required phase.
A rise towards either end of the range means those phases are being served by less reliable geometries, which is worth knowing before those elements are placed at the array edge where the illumination is weakest.
The candidate count is the useful companion curve — where it is close to one, the table has no choice and the ranking is not doing any work.

#align(center)[
  #figure(
    image("../simulations/data/uc_lookup.pdf", width: 88%),
    caption: [Quality of the selected cell across the phase range: ensemble uncertainty, tolerated bias, and the number of competing candidates per phase slot.],
  ) <fig_uc_lookup>
]

== Result at $epsilon_r = 4.5$

Run at a tolerated-bias floor of $10$ micrometres, the covering returns three heights — $7.9$, $9.2$ and $10.0$ mm — spanning $2.1$ mm with a largest step of $1.3$ mm, and the three together cover the full $360 degree$ range without a gap.
Tightening the floor to $13$ micrometres costs five heights — $6.4$, $8.0$, $8.6$, $9.0$ and $9.9$ mm — spanning $3.5$ mm with a largest step of $1.6$ mm.
That solution is also complete, but it reaches across the dead band between the two resonances and is rejected for that reason: it satisfies the coverage criterion while violating the assumption that all elements operate in the same electromagnetic regime.
This is exactly the case the height-span term in the ranking exists to catch, and it is worth noting that the span penalty alone would not have caught it — the two criteria agree here only because the wider selection also needs more heights.

The robustness sweep puts the sensitivity of that conclusion in perspective: at an assumed bias of $20$ micrometres only $86 degree$ of the range survives, at $15$ micrometres $273 degree$, at $13$ micrometres $332 degree$, and the full range is recovered at $10$ micrometres and below.
The design is therefore viable but not generously so, and the accuracy of the printer is the single number the whole selection hangs on.

Two features of the result are worth recording.
First, the cells that are actually selected come from the middle of the ratio range, not from its top.
The highest-anisotropy cells are where $Delta phi = 90 degree$ is easiest to reach, but they are also where the offset changes fastest with geometry, so the tolerated bias falls faster than the feasibility of the target improves.
Second, the low-ratio part of the grid contributes nothing at all to any selection — those cells cannot reach the required offset — so the effective design space is a narrow band in the $(a, "ratio")$ plane rather than the full rectangle that was swept.
@fig_uc_ratio_utilisation makes that visible by plotting, for each ratio, how many points pass the $Delta phi$ test and how many survive the remaining filters, together with the fraction that survives.
Where the fraction collapses the geometry is being rejected; where the population itself is small the geometry was simply never proposed in quantity, and the two cases are distinguished by the two curves rather than by the survivor count alone.

#align(center)[
  #figure(
    image("../simulations/data/uc_ratio_utilisation.pdf", width: 92%),
    caption: [Ratio utilisation pooled over all heights: points reaching $Delta phi = 90 degree$, points surviving every filter, and the fraction between them.],
  ) <fig_uc_ratio_utilisation>
]

#pagebreak()
= Inverse Design of the Unit Cell

The surrogate predicts the response of a given geometry, and thus enables to run optimization to achieve every needes phase delay and ensude correct $Delta phi$.

Although error of the surrogate model is quite small it's still worth to make sure that selected cells are as accurate as possible.
To do this for any needed phase delay $phi$ geometric sizes are retrieved from the model and used to seed an optimizer that's using CST directly.
In addition this step fixes issue where the surrogate model is computed on a discrete grid - thus $phi$ and $Delta phi$ values don't match exactly.
Here an configuration close in behaviour is picked and optimize to achieve exact paramters.

This step isn't strictly neede on $epsilon_r = 4.5$ where manufacturing tolerances will make any small improvement here meaningless, but at higher permittivites where the model perforamnce is slightly degredad it's a needed step.


== The Problem the Search Solves
- Array synthesis fixes two numbers for every element: an ideal reflected phase $phi_"ideal"$, and the polarization requirement $Delta phi_"ideal" = 90 degree$.
- The surrogate is asked for a geometry realizing both, and answers with a *proposal*: a seed $(a, "ratio")$ together with its own predicted $phi$ and $Delta phi$ for that seed.
- The proposal is not the answer.
  - It is the output of a regression whose error is of order $1 degree$ RMS in the calibrated region ($epsilon_r = 4.5$) and markedly worse in the elongated, high-permittivity corner.
  - The seed is therefore expected to miss the target by roughly the model's own error, and that miss is precisely what has to be removed.
  - The target the search works toward is always the *ideal*, never the surrogate's prediction of the seed. That is for example surrogate model predicts $89.1 degree$ phase delta, optimizer tries to achieve $90 degree$. The surrogate supplies a starting point; it does not supply a specification.
- Since just fine tuning is being done and we can be reasonably sure that desired solution is closed to starting point this optimization is fast.
  - The budget is capped at `MAX_RUNS_PER_TARGET` $= 24$ solves per target, and in practice far fewer are used. Most cells converge after just 4 iterations.

== The Residual System
- The two quantities of interest are packaged into a residual vector, ordered $Delta phi$ first and $phi$ second:
  $ bold(r)(bold(x)) = vec(
      "wrap"_(180)(Delta phi (bold(x)) - Delta phi_"ideal"),
      "wrap"_(180)(phi (bold(x)) - phi_"ideal"),
    ) $
  where $bold(x) = (a, "ratio")$ and $"wrap"_(180)$ maps an angle into the half-open interval from $-180 degree$ to $+180 degree$.
- The wrap is essential rather than cosmetic.
  - Phase is only defined modulo $360 degree$, so a raw difference of $359 degree$ is a miss of $1 degree$, and a residual left unwrapped would report the reverse.
  - Wrapping keeps the residual continuous through resonance, which is exactly where the response moves fastest and where the search is most likely to be operating.
- The two components are not comparable in raw degrees, and a step that trades one against the other needs a common currency. The residual is therefore normalized by an acceptance tolerance per component:
  $ C(bold(x)) = (Delta phi_"res" \/ Delta phi_"tol")^2 + (phi_"res" \/ phi_"tol")^2 $
  with $Delta phi_"tol" = phi_"tol" = 0.25 degree$ at present.
- The cost $C$ is dimensionless and reads directly as a squared number of tolerance units.
  - A point is accepted as converged when each component is within its own tolerance, which corresponds to $C <= 2$.
  - Using $C <= 2$ as the criterion rather than a single scalar threshold matters: a scalar would allow one component to sit far outside tolerance while the other is exact, which for a polarization-converting cell is not an acceptable design.
- The tolerances are not arbitrary.
  - They are set well below the surrogate's own $1 degree$ RMS error, deliberately: the point of the CST stage is to obtain an accuracy the surrogate cannot reach, so the acceptance limit must be finer than the model it is verifying.
  - Tightening them is not free. As shown below, the tolerance also enters the sizing of the search box, so a stricter acceptance criterion simultaneously makes the search more cautious per step.

== The Jacobian by Finite Differences
- The response is a black box, so the derivative has to be measured rather than differentiated. Each column of the Jacobian is a forward difference along one geometry axis:
  $ J[:, j] approx (bold(r)(bold(x) + h_j bold(e)_j) - bold(r)(bold(x))) \/ h_j $
- This costs two additional CST solves per target, one per axis.
  - Together with the reference point that is three samples for the six numbers in a $2 times 2$ Jacobian plus a constant offset, so the system is over-determined and is solved by least squares rather than by exact differencing.
  - The fit is abandoned with an explicit error if the two difference directions come out collinear, because a singular Jacobian carries no usable direction information and any step derived from it would be meaningless.
- The probe distance $h_j$ is chosen in two regimes.
  - On the first pass there is no sensitivity information at all, so the probe falls back to the smallest box, $(0.020, 0.020)$.
  - After a rejected step the probe moves out to the current box half-widths, that is to the edge of the region the following step will actually traverse.
  - The reasoning is that a secant is only a good approximation of a derivative over the interval it was measured across, and the relevant interval is the one the step is going to cover. Measuring the slope over the traverse distance is the honest choice.
- A central difference is not used.
  - It would double the solve cost for a second-order accuracy gain that is not the binding error; the surrogate's own $1 degree$ error dominates the finite-difference truncation error at these step sizes by a wide margin.

== The Step Itself
- Given a Jacobian, the step that zeroes the residual under the linear model is the solution of a $2 times 2$ linear system:
  $ J bold(d) = -bold(r) $
- Because the system is square, both residuals are driven to zero in a single move provided the linear model holds over that distance. This is what makes the method affordable: two solves to measure the Jacobian, one solve to test the resulting step, and the residual is gone.
- The exact solve is abandoned when the Jacobian is close to singular, that is when $op("cond")(J) > 10^6$. There a damped least-squares step is taken instead:
  $ (J^T J + lambda I) bold(d) = -J^T bold(r), quad lambda = 10^(-6) max(op("tr")(J^T J), 1) $
- The near-singular case has a physical meaning worth stating, because it is not a numerical accident.
  - It occurs when the two geometry axes push $phi$ and $Delta phi$ in nearly the same direction, so the two rows of the Jacobian are almost parallel.
  - Geometrically, that means the cell can be moved in a way that changes the absolute phase a great deal while barely touching the inter-axis offset, or the reverse, and the exact solution to that demands an enormous excursion.
  - The damping shortens the step into the direction the data actually supports and leaves the remainder for the next stage.
  - It is reached rarely, because the whole point of using an elliptical cross-section is that $a$ and $"ratio"$ act on the two quantities differently.

== First Derivatives Are Sufficient Here
- The system has two unknowns and two residuals, and both residuals are wanted at zero. That is a root-finding problem, not a minimization problem, and the distinction is what makes first derivatives enough.
  - A minimization step needs curvature, because it is trying to locate the bottom of a bowl and a slope alone cannot say where the bottom is.
  - A root-finding step on a square system does not: the linear model $bold(r) + J bold(d) = 0$ already has a unique solution, and that solution is exactly the point where both residuals vanish under the model.
  - Multiplying the square system by $J^T$ gives the normal equations of a least-squares fit, so the two formulations agree here. Working with the square system directly is simply the cheaper way to write the same answer, and it needs no second derivative to form.
- The curvature information is not discarded, it is supplied differently.
  - It enters through the trust region: the box says how far the first-order model may be believed, and the box shrinks when it turns out to be believed too far.
  - This is a coarser instrument than an explicit curvature term, but it is the only one available when the response is a black-box full-wave solve and the second derivative would cost another two solves per stage to estimate.
  - #TODO cite a standard reference for trust-region methods (Nocedal and Wright, or the trust-region discussion in @Forrester2008).

== Why a Trust Region at All
- The step derived above is only as good as the linear model it came from, and there are three separate reasons that model can be wrong. The box is a single instrument that answers all three.
- The first is the one that motivates a length limit most directly: the exact solve has no notion of distance.
  - $J bold(d) = -bold(r)$ returns whatever vector happens to zero the residual under the linear model, and that vector can be arbitrarily long for two reasons, both of which occur here.
  - A large residual makes the step proportionally long, and the seed residual is expected to be of the order of the surrogate's error, so the first step of every run is the longest one it will take.
  - A near-singular Jacobian makes the step long even for a small residual, because the two rows nearly agree and the solution has to travel a long way to produce a small differential effect.
  - A long step is not merely wasteful. It is evaluated against a model whose accuracy degrades with distance, so the longer the step, the less its prediction means.
- The second is the surrogate's own error.
  - The measured residual is not the true residual; it carries roughly $1 degree$ of noise per component.
  - A step that zeroes the measured residual therefore zeroes it only to within that noise, and no longer step can recover precision the measurement does not contain.
  - This is the same argument that sets the tolerance below the noise, seen from the other side: the budget is a statement about how much phase movement is worth trusting, and past a couple of noise widths the linear model is interpolating between measurements it cannot resolve.
- The third is the curvature of the response, and it is the strongest of the three.
  - Both $phi$ and $Delta phi$ vary on the scale of a resonance, and the search operates in the region where the reflection phase is swinging fastest.
  - Over a short interval the response is close to its tangent plane. Over a long one it is not, and the tangent plane's prediction of where the residual reaches zero becomes progressively more optimistic.
- Making the box a single instrument is a deliberate simplification.
  - A length limit handles the unbounded solve.
  - Expressing that limit in tolerance units handles the noise floor automatically, because the budget is then a small multiple of the model's own uncertainty rather than a length in millimetres chosen by hand.
  - Halving the limit when a prediction fails handles the curvature, by locating the radius empirically instead of assuming it.
  - Three separate mechanisms would mean three sets of constants to calibrate. One box with one budget and one shrink factor means two.

== Keeping the Step Inside the Box
- The step is then scaled so that it fits inside a box centered on the current point:
  $ bold(d) arrow.l (bold(d)) / (max_j (|d_j| \/ h_j)) quad "when" max_j (|d_j| \/ h_j) > 1 $
- The scaling divides the *whole* step by a single number, so its direction is untouched. Only its length changes.
  - Per-axis clipping would instead shorten each component independently, which rotates the step.
  - The direction is the part the Jacobian actually determined: it encodes the ratio in which $a$ and $"ratio"$ must move to trade $phi$ against $Delta phi$. Rotating the step destroys that ratio, and a step with the wrong ratio does not zero either residual even under the linear model it was derived from.
  - Scaling preserves the ratio exactly, so the clamped step is still the linear model's own answer, just delivered over a shorter distance.
- The clamp only ever shortens. A step already inside the box is passed through unchanged, so a well-conditioned, well-scaled Jacobian is not penalized.

== How the Box Is Sized
- The initial box is derived from the Jacobian, so the search's first move is already scaled to the physics of the region it starts in:
  $ h_j = op("clip")(B \/ norm(J_"norm"[:, j]), h_j^"min", h_j^"max"), quad J_"norm" = op("diag")(Delta phi_"tol"^(-1), phi_"tol"^(-1)) J $
  with $B = 8$ tolerance units of budget.
- The normalization is what makes a column norm meaningful here.
  - The two rows of $J$ carry different physical units: the first row, the $Delta phi$ residual, is in degrees of differential delay per millimetre, and the second row, the $phi$ residual, is in degrees of offset per millimetre.
  - Dividing each row by its own tolerance puts the whole matrix into tolerance units, so a unit step along axis $j$ moves the objective by $norm(J_"norm"[:, j])$ tolerance units, and the two rows become comparable.
- Inverting that relation gives the half-width that spends exactly the budget, which is where the rule comes from.
  - A sensitive axis has a large column norm and therefore a small box: the response moves fast, so a small geometry change already uses up the budget.
  - A flat axis has a small column norm and therefore a large box, capped at `BOX_MAX_*` because past that point the limit is no longer the linearization but the surrogate's own error.
  - A completely flat axis, with a zero or non-finite norm, is assigned the maximum width rather than triggering a division by zero.
- The lower clamp exists for a different reason: the search has to be able to express a correction at all, so the box is never allowed below $(0.020, 0.020)$.
- Since both tolerances are currently equal to $0.25 degree$, the formula collapses to a form that is easier to read in degrees:
  $ h_j = op("clip")(B dot "tol" \/ norm(J[:, j]), h_j^"min", h_j^"max") $
  so the box edge is the distance at which the linear model predicts $B dot "tol" = 2 degree$ of phase movement.
- Two consequences follow that are easy to miss.
  - The half-width is proportional to the tolerance. Halving the tolerance from $0.5 degree$ to $0.25 degree$ halves the physical size of the box, so the search becomes both stricter in what it accepts and more conservative in how far it moves per stage. A run that converged under the looser tolerance may need more stages under the tighter one.
  - The budget is a single global constant rather than something evaluated per geometry, because only a single RMS figure is available for each output and not a dense error surface. Per-geometry sizing would need a spatial error model the ensemble does not currently provide.
- With $B = 8$ and a calibrated spread of about $1 degree$, the box edge corresponds to roughly two standard deviations of predicted movement. That is a defensible reading of the budget: trust the linearization out to where it predicts about twice the model's own uncertainty, and no further.

== Why the Box Contracts on Failure
- Stated in plain terms, the situation the mechanism handles is this: the search asked the linear model how far to move, moved that far, and the result was no better than where it started. Something about the request was wrong, and the only question is what.
  - The direction cannot be blamed confidently, because the Jacobian was measured at the starting point and the measurement is not obviously broken.
  - The distance can be blamed, because the model's accuracy is known to degrade with distance and nothing else in the procedure was assuming anything about distance.
  - So the response is to distrust the distance, and to distrust it by an amount that is guaranteed to be a real reduction rather than a marginal one.
- The linear model $bold(r)(bold(x) + bold(d)) approx bold(r) + J bold(d)$ is a local statement: it is accurate only within some radius, and that radius is unknown in advance.
  - The step is derived by pretending the model holds exactly out to $bold(d)$, which is an assumption, not a fact.
  - The clamp already prevents the step from leaving the box, so the assumption under test is a bounded one: *the linear model is good enough somewhere inside this box*.
  - If the resulting candidate comes back with a cost no better than the current point, the assumption was false at that distance. The model over-predicted the improvement available.
- It is worth being precise about what the failure does and does not say.
  - It says nothing about the sign of the step. The Jacobian still has the right general shape, and the direction it proposed is still a direction in which the residuals change, just not by the amount predicted.
  - It says nothing about the target being unreachable either. A single failed stage in one region is compatible with the target being perfectly attainable from a slightly different starting point.
  - What it does say is that the true response has curved away from its tangent plane by enough that the tangent plane's prediction of a decrease is no longer true. The distance at which that happened is an upper bound on the radius of validity.
  - That is the entire content of the failure: a bound on a radius. So the response is to act on the radius, which is the one quantity the failure informs.
- Halving is the smallest response that is guaranteed to be a genuine reduction and still cheap to reason about.
  - It is not derived from the observed error; the size of the miss could in principle be used to fit the radius more finely. That is deliberately not done, because the surrogate's own $1 degree$ noise is comparable to the miss, so a finely fitted radius would be fitting noise.
  - A conservative factor keeps the estimate on the safe side. Over-shrinking costs stages; under-shrinking costs repeated failures.
  - The factor is a single constant, `BOX_SHRINK`, so the whole behavior is one number to tune rather than a formula with free parameters.
- The alternative, a line search, keeps the radius and searches along the direction for a better step length. Both are answers to the same failure; the reduction is chosen here for two reasons.
  - A line search presumes the direction is right and only the length is wrong. That presumption is reasonable when the model is a good local approximation, and unreasonable when it is not, which is exactly the situation being handled.
  - Halving the box also halves the probe distance, so the Jacobian is re-measured over a shorter interval. The re-measurement improves the slope estimate and the direction together, which a line search along a stale direction cannot do.
- There is a second, more concrete reason specific to this response, and it is the one that matters physically.
  - The phase curve is strongly curved close to resonance. A secant measured across a long interval is a poor estimate of the local slope there, because the interval spans a meaningful part of the curvature.
  - Halving the box halves the probe distance, so the secant is taken where the curve is closer to straight. The measured slope then describes the region the next step will actually traverse, which is the only region whose slope matters.
  - This is why the shrink is tied to the box and not merely to the step length: the box sets the probe distance, and the probe distance sets the quality of the slope.
- What the two live targets do and do not demonstrate is worth stating plainly, because it bounds how much of this section is verified rather than argued.
  - Both targets converged in a single stage, so the shrink path was not exercised by either run. Everything above about contraction is derived from the code and from the geometry of the problem, not from an observed rejection.
  - What the data does show is that the slope is region-dependent. The $a$ column of the Jacobian is $-292.8$ on the $45 degree$ target and $-273.5$ on the $30 degree$ one, a difference of about seven percent for the same nominal geometry change.
  - That seven percent is the quantity the shrink-and-re-measure mechanism exists to track. A search that measured the Jacobian once and reused it would carry that error through every subsequent stage, and the error grows as the step lengthens. Re-measuring after a shrink keeps the slope current over the interval actually being used.
  - The failure mode is therefore plausible rather than hypothetical: it is the same curvature that produces the seven percent, extrapolated past the radius where the tangent plane is still a fair description.
- The rejection test is applied to the candidate against the current point, not against the best point seen so far.
  - This matters because the two can differ. A stage can be accepted, moving the iterate to a slightly better point, while the best point remains an earlier one.
  - Comparing the candidate against the current point asks the question the shrink logic needs answered: did the linear model, expanded *here*, deliver an improvement? Comparing against the best point would instead ask a question about the whole history, and a candidate that improves on the current point but not on the best one would then be misread as a model failure and trigger a spurious shrink.
- Shrinking the box is not the same as lowering `BOX_BUDGET_TOL`.
  - The budget is a statement about how much phase movement the surrogate's linearization can be trusted over; it is a property of the model.
  - A shrink is a statement that the current linearization failed *inside* that budget; it is evidence of curvature the linear model cannot represent, not evidence that the budget was set wrong.
  - Conflating the two would mean permanently distrusting the model after a single bad step in one corner of the space. The shrink is local and forgotten as soon as the search moves; the budget is global and applies everywhere.
- The box is also not refitted from the new Jacobian after a shrink.
  - `box_half_widths` is applied only on the first pass, and thereafter the box evolves by halving alone.
  - This is deliberate. The box is a statement about the radius over which the surrogate's proposal can be trusted, and that radius is a property of the model in that region, not of the local slope.
  - Recomputing it from the shrunken Jacobian would grow the box straight back out whenever the new slope happened to be flat, defeating the shrink entirely. A flat slope means a small column norm, which means a large half-width, so the refit would immediately undo the reduction the failure just justified.
  - Keeping the two mechanisms separate also keeps them interpretable. The box records accumulated evidence about curvature; the Jacobian records the current slope. Mixing them into one quantity would leave neither readable.
- Failure is not free, and the accounting differs by failure kind.
  - A step that lands outside the designer grid is caught *before* the solve, so it costs nothing beyond the two re-probe solves.
  - A step that is inside the grid but does not reduce the cost costs the wasted candidate solve plus the two re-probes, that is three solves.
  - This asymmetry is why the grid check is placed before the solve rather than after. The grid check is free and the solve is not, so the cheap test is done first.
- Shrinking terminates. `_shrink` returns nothing once the box would drop below `BOX_MIN_*`, and the caller then stops with the reason `box collapsed` rather than looping on steps too small to mean anything.
  - Since the box halves each time and the `a` width spans a factor of only about $12$ between `BOX_MIN_DA_MM` and `BOX_MAX_DA_MM`, just a handful of shrinks are available before collapse.
  - A target that keeps failing therefore dies quickly instead of consuming the whole budget.
  - Collapse is a meaningful outcome rather than a failure of the code. It reports that the search could not find a radius, anywhere down to the smallest one it can express, in which the linear model predicts an improvement that survives the solve. For this response that is real evidence about the region, not an artifact of the stopping rule.

== One Pass Through the Loop
- Putting the pieces in order makes the control flow readable as a sequence of questions, each with a single answer and a single consequence:
  - *Is the Jacobian known?* If not, two probes are solved and the matrix is fitted. On the very first pass the box is also sized here, because the sensitivity needed to size it has only just become available.
  - *What step does the model propose?* The square system is solved exactly, or with damping if the matrix is close to singular.
  - *Is the step inside the box?* The clamp answers this by construction, shortening the step along its own direction if not. This test cannot fail, which is why it is not a branch.
  - *Is the step large enough to be meaningful?* If both components are below the rounding resolution, the search has run out of representable moves and stops.
  - *Is the candidate on the designer grid?* If not, the box is halved and the Jacobian dropped, and the stage ends without a solve. The grid is a constraint on where the search may go at all, so there is nothing to learn from evaluating a point outside it.
  - *Does the candidate actually improve on the current point?* This is the only question that requires a solve to answer, and the only one whose answer is not known in advance. A no triggers the shrink; a yes advances the iterate.
  - *Is the best point within tolerance?* Checked after every solve, so the loop exits the moment any evaluated geometry is good enough.
- Two features of that ordering are deliberate.
  - The cheap tests come first. Grid membership costs nothing, a solve costs about ten seconds, so the free test is placed before the expensive one. A stage that dies on the grid never pays for a solve.
  - The Jacobian is discarded whenever the box changes, not merely when a step is rejected. A shrink invalidates the measurement because the probes were taken at the old distance; keeping the matrix would mean computing a step from a slope measured over an interval the search has just declared untrustworthy.
- The loop therefore alternates between two kinds of work: measuring, which costs two solves and produces a slope, and testing, which costs one solve and produces evidence about whether that slope was worth anything at that distance. Nothing else in the procedure is doing anything more subtle than that.

== A Worked Stage, in Numbers
- The description above is easier to trust once one stage has been followed through with real solver output. The numbers below are taken from the first live run of the pipeline, on the $phi = 45 degree$, $Delta phi = 90 degree$ target at $h = 9.40$~mm and $epsilon_r = 4.5$.
- The surrogate proposes a seed of $a = 1.7350$~mm and $"ratio" = 1.7425$, which solves to $phi = 45.485 degree$ and $Delta phi = 91.020 degree$.
  - Both residuals are outside the $0.5 degree$ tolerance that was in force at the time: $bold(r) = (1.020 degree, 0.485 degree)$, with the offset residual listed first.
  - The miss is of the order of the surrogate's own quoted accuracy, which is the expected division of labor. The surrogate supplies a starting point good enough that the local linearization is already valid there, and the solver supplies the rest.
- Two probes are then solved to measure the Jacobian, one per axis, each $0.020$ away from the seed.
  - Moving $a$ by $+0.020$~mm moves $Delta phi$ by $-1.069 degree$ and $phi$ by $-5.857 degree$.
  - Moving $"ratio"$ by $+0.020$ moves $Delta phi$ by $+2.171 degree$ and $phi$ by $+2.248 degree$.
- Dividing by the probe distance gives the matrix, rows $(Delta phi, phi)$ and columns $(a, "ratio")$:
  $ J = mat(-53.4, 108.5; -292.8, 112.4) quad "degrees per mm and per unit of ratio" $
- Three features of that matrix are worth reading off, because they are what the rest of the machinery responds to.
  - The two columns point in clearly different directions, so the matrix is well conditioned, with $op("cond")(J) approx 4$. The damped branch is nowhere near being reached on this target, which is the typical situation.
  - The asymmetry is in the row magnitudes. The absolute phase responds to $a$ about five and a half times more strongly than the inter-axis offset does, while both outputs respond to $"ratio"$ with almost the same strength, about $110 degree$ per unit.
  - That mismatch is why a single axis cannot finish the job, and it is worth following through. Both entries of the $a$ column are negative, so advancing $a$ alone does move both residuals toward zero. But the amounts disagree: zeroing the offset residual needs $Delta a = 1.020 \/ 53.4 = 0.019$~mm, and that same move would overshoot the phase residual by $0.019 dot 292.8 = 5.6 degree$. The two outputs want different amounts of the same move. Only a second axis, whose column points elsewhere, can supply the difference. This is the whole reason for solving a coupled system rather than tuning one variable at a time, and it is the quantitative form of the argument for an elliptical cross-section.
- Solving $J bold(d) = -bold(r)$ gives $bold(d) = (-0.0024 "mm", -0.0106)$.
- The sensitivity rule asks for half-widths of $(0.0134 "mm", 0.0256)$ here, but the $a$ width is floored at `BOX_MIN_DA_MM`, so the box in force is $(0.020, 0.0256)$.
  - The step therefore consumes about an eighth of the box along $a$ and about two fifths along $"ratio"$, and the clamp does nothing. The raw step is taken unchanged.
  - The flooring is worth noticing. On this target the rule wanted a box *smaller* than the search permits, which is a statement that the response is locally sensitive enough that even the minimum usable correction already moves the outputs appreciably.
- The candidate solves to $phi = 44.968 degree$ and $Delta phi = 89.981 degree$, a residual of $(-0.019 degree, -0.032 degree)$, and the search stops.
  - The linear model predicted a residual of exactly zero. It missed by about $0.03 degree$, roughly one sixteenth of the tolerance, which is the surrogate's own noise rather than the linearization's error.
  - That is the good case, and it is the common one in a well-behaved region. The box and its contraction exist for the other case, discussed above: a stage where the linearization turns out to have been believed too far.

== Best So Far, Not Latest
- The search keeps the best point it has seen, not the most recent one, and it reports that point as the result.
  - The iterate can be made worse: a step may be accepted only because it improves slightly, and a later step from there may be worse than a point passed through two stages earlier.
  - Since every candidate has already been solved, keeping the best costs nothing and guarantees the result is never worse than the seed.
- This interacts with convergence correctly: the converged test is applied to the best point, so the search stops as soon as *any* evaluated geometry satisfies the tolerance, even if the current iterate is elsewhere.

== The Designer Grid Is a Separate Constraint
- The box is local, centered on the current point, and derived from the Jacobian. The grid is global, and comes from what the surrogate dataset covered and what the printer can physically make:
  $ A_"min" <= a <= A_"max", quad "ratio" >= "RATIO_FLOOR", quad "ratio" <= "RATIO_MAX", quad b = a \/ "ratio" >= B_"min" $
- These are unrelated kinds of constraint and they fail for different reasons.
  - A box violation means the step was too long. It is handled by the clamp and can never actually occur, because the clamp enforces it by construction.
  - A grid violation means the step, however short, walked off the region where either the model or the printer is valid. Shortening the step does not necessarily help, but it does move the target back toward the interior, so the same shrink-and-retry response is used.
  - The realistic violation in this design space is $b$: pushing $"ratio"$ up while holding $a$ drives the semi-minor axis toward the printability floor, which is precisely the conflict between a large inter-axis offset and a printable pillar.
- Because the clamp guarantees the box constraint, the out-of-bounds test in the loop can only ever be reporting a grid violation. The two are checked separately for that reason.

== What the Search Costs
- The solve budget is accounted per role, which is what makes the cost of each stage visible in the run log:
  - one seed solve,
  - two probe solves per Jacobian estimate,
  - one solve per candidate step, whether it is accepted or rejected,
  - plus verification solves, which are recorded separately and do not count toward the search.
- A clean stage therefore costs three solves and a rejected step costs three more. The full budget of $24$ allows a seed, an initial Jacobian, and roughly seven candidate steps with the accompanying re-probes, which is generous for a two-dimensional problem.
- The first live run of this pipeline converged on a $phi = 45 degree$ target in four solves over two stages, ending at $a = 1.733$~mm and $"ratio" = 1.732$ with residuals of $0.03 degree$ and $0.02 degree$.
- Every solved geometry is written to a store keyed by its geometry, so a repeated run reuses earlier results as cache hits instead of re-solving. This is what makes iterating on the tolerances affordable.

== Stopping Conditions
- The loop terminates for one of a small number of reasons, each recorded explicitly so a failure can be diagnosed rather than guessed at:
  - `converged`: the best geometry satisfies both tolerances.
  - `stage limit`: `MAX_STAGES` $= 3$ iterations were used without convergence. This is the most likely reason for a near miss, and raising the limit is the first thing to try before concluding a target is unreachable.
  - `solve budget exhausted`: the cap of $24$ solves per target was hit.
  - `no in-bounds probe point`: the current geometry sits on a grid boundary, so no forward difference can be formed.
  - `jacobian failed`: the two probe directions were collinear.
  - `step below resolution`: both step components fell under $(0.002, 0.002)$, that is below what the four-decimal geometry rounding can express meaningfully.
  - `box collapsed`: the box shrank past `BOX_MIN_*` while the residual was still not decreasing.
- The distinction between the last two and the rest is worth keeping in mind when reading results. They are the only outcomes that indicate the target itself may be unreachable rather than the search having run out of room; the others are budget questions.

== Summary of the Procedure
```text
solve the seed; if it is within tolerance, stop

for stage in 1..MAX_STAGES:
    if the Jacobian is unknown:
        probe (a + h_a, ratio) and (a, ratio + h_r)     2 solves
        fit J by least squares over the three points
        on the first pass only: size the box from J

    d = solve(J, -residual)                 exact, damped if cond(J) is huge
    d = d / max_j(|d_j| / h_j)              scale along its own direction
    if |d| is below resolution: stop

    candidate = current + d
    if candidate is off the designer grid:  halve the box, drop J, retry
    solve candidate                         1 solve
    best = whichever of best and candidate is better
    if best is within tolerance: stop
    if candidate is not better than current: halve the box, drop J, retry
    current = candidate
```
- The three ideas the procedure rests on are worth naming once more, because each of them answers a question the naive version of this loop would get wrong.
  - The Jacobian is measured, not assumed, so the search adapts to whichever region it starts in rather than to an average over the space.
  - The step is scaled rather than clipped, so the trade between the two geometry axes that the Jacobian measured is preserved.
  - The box is sized from the model's sensitivity and halved only on evidence of failure, which is the substitute for the curvature information a black-box solve cannot supply.

#pagebreak()
= Angle of Incidence

- Everything up to this point was done at normal incidence.
  - The unit cell was characterized with a single pair of Floquet ports at $theta = 0$.
  - The search then solved for $(a, "ratio")$ that produce $Delta phi = 90 degree$ under that one condition.
- A reflectarray is not illuminated at normal incidence.
  - The feed sits at a finite distance, so the ray to the center of the aperture and the ray to its rim arrive at different angles.
  - The largest incidence angle is fixed by the focal ratio, $theta_"max" approx arctan(D / (2 f))$ for aperture diameter $D$ and focal length $f$.
  - A focal ratio of $1.0$ gives $theta_"max" approx 27 degree$, a ratio of $0.5$ gives $45 degree$, and $0.4$ gives $51 degree$.
- So a cell that is perfect at $theta = 0$ is used, over most of the aperture, at an angle it was never designed for.
  - What that does to the design, and what can be done about it, is the subject of this section.

== What Changes When the Cell Is Tilted

- One convention has to be fixed before any of this is compared with a simulation, because the literature does not agree on one.
  - Here $theta$ and $phi$ are two independent tilts: $theta$ tilts the incidence direction towards the $x$ axis, $phi$ towards the $y$ axis.
  - This is deliberately not the azimuth sweep used in much of the metasurface literature, where the incidence plane rotates about the normal at fixed $theta$.
  - The two agree at $theta = 0$, and the difference matters as soon as both are non-zero, so the convention has to be stated whenever a number is quoted.
- Tilt enters through two different mechanisms, and only the first of them is a property of the cell.
  - Geometrically, the wave now travels through the pillar at an angle, so the effective path length through the material changes, and it changes differently for the two polarizations.
  - Electromagnetically, the reference impedances of the two polarizations stop being equal, which changes how the measured data has to be interpreted.
- The first mechanism is what the thesis cares about physically: both $phi$ and $Delta phi$ drift as $theta$ grows, and they drift at different rates, so a design that is correct at $theta = 0$ is not correct at $theta = 30 degree$.
- Every ellipse is rotated by $45 degree$ in the array plane, so the cell's principal axes are the diagonals of the array grid, not its axes.
  - A linearly polarized feed aligned with an array axis therefore splits its power equally between the two principal axes.
  - That equal split is exactly what the conversion needs: two modes of comparable amplitude whose reflection phases differ by $90 degree$.
- Because the principal axes are the diagonals, the two diagonals are also the cell's mirror planes.
  - Cross-polarized reflection therefore vanishes exactly on the diagonals, at any incidence angle, by symmetry alone.
  - It is largest along the axes, that is at $phi = 0 degree$ and $phi = 90 degree$.
  - This is a statement about the geometry of the cell, not an assumption about how the incident wave happens to be oriented.
- Away from those planes the $2 times 2$ reflection matrix expressed in the cell's own axes is full.
  - Rotating it into any other basis is always a valid change of basis and costs nothing.
  - What fails is assuming the matrix is diagonal in the first place.
- Carrying the full matrix costs no extra solves.
  - One solve with both Floquet modes excited yields all four $S$-parameters.
  - Reciprocity makes the matrix symmetric, $S = S^"T"$, at every angle.
- Neither the feed polarization nor the cell orientation changes with incidence angle, so the intended operation does not change either.
  - What changes is the cell's response: at oblique incidence the two principal directions stop being decoupled, so power fed into one returns partly in the other.
  - That coupling depends on the azimuth of the incidence plane, and no choice of $(a, "ratio")$ in a single cell can cancel it.
  - The aperture-level design has to absorb it, which is a constraint the normal-incidence search never saw.

== The Reference Impedance Is Not 377 Ohm

- The transverse-electric and transverse-magnetic waves see different impedances at oblique incidence.
  - For a homogeneous region, $Z_0^"TE" = eta_0 / cos theta$ and $Z_0^"TM" = eta_0 cos theta$, with $eta_0 = 376.73$ Ohm.
  - The two are equal only at $theta = 0$ and diverge as soon as the incidence becomes oblique.
- A Floquet port set up for oblique incidence uses exactly these angle-dependent values as its reference impedances.
  - This is not an inference from the simulator's documentation; it is stated and used explicitly in published work characterized in CST @Sun2026.
  - The same work converts the extracted scattering matrix to an impedance matrix with a diagonal matrix of port-specific reference impedances precisely because the ports do not share one.
  - The power-wave convention behind that conversion is the standard one @Kurokawa1965, and the conversion itself is tabulated in @Frickey1994.
- The practical consequence is that the stored $S$-parameters are power-normalized per port, not referred to a single impedance.
  - Recovering field amplitudes from them means applying $R = D S D^(-1)$, where $D$ is the diagonal matrix of the two square roots, $sqrt(Z_0^"TE")$ and $sqrt(Z_0^"TM")$.
  - The two factors are real and positive, so they cannot change any phase.
- Therefore the correction does not apply to every quantity, and applying it everywhere wastes work.
  - $Delta phi$: neither correction is needed.
    - The propagation term is common to both polarizations at a given angle, so it cancels in the difference, and the impedance factors are real and so cannot move a phase.
  - $phi$: the de-embedding is needed and the impedance correction is not, because the reference-plane offset does not cancel while the impedance factors drop out of a phase.
  - Axial ratio and cross-polarization: the impedance correction is needed and the de-embedding is not, because they are formed from magnitudes at a single angle.
- Neglecting the impedance step is not a small error once the angle is large.
  - The off-diagonal terms pick up a factor $1 / cos theta$ relative to the diagonal ones.
  - At $theta = 45 degree$ that is a factor of $1.41$, a $3$~dB distortion of the polarization state.
  - An axial ratio computed naively from power-normalized numbers therefore cannot be trusted near the $1.5$~dB the design is trying to reach.
- The order of operations matters: the metrics must be formed after the correction, never before.
  - In particular the matrix must not be diagonalized in the naive basis and then corrected.

== The Reference Plane Is Not Known

- The phase of a reflection coefficient is referenced to the port plane, not to the surface of the cell.
  - Tilting changes the electrical distance from that plane to the cell, so part of the measured phase change with $theta$ is propagation and not cell behavior.
  - The spurious phase relative to normal incidence is $k_0 d (cos theta - 1)$, where $d$ is the distance from the reference plane to wherever the cell's response is defined.
- The size of the effect is not negligible.
  - At $30$~GHz, $k_0 = 0.628$~rad/mm, so $d = 5$~mm gives $-24 degree$ at $theta = 30 degree$ and $-64 degree$ at $theta = 50 degree$.
  - Both numbers are far outside the tolerance the search works to.
- Here $d$ cannot be known, and this is the awkward part.
  - The pillar region is not a homogeneous block of material; it is a lattice of elliptical pillars whose effective index depends on $a$ and $"ratio"$ themselves.
  - There is therefore no single de-embedding length that is correct for every cell, and no amount of care with the simulator will produce one.
- The way out is to stop trying to know $d$ and to measure it instead.
  - Solve the same cell at several angles, and regress the measured phase against $(cos theta - 1)$.
  - The slope of that line is $k_0 d$ directly, for that cell, with no geometric assumption at all.
  - The intercept is the normal-incidence phase, so the correction is anchored to a quantity already trusted.
- Note that this regression is only needed for the absolute phase.
  - Any quantity that is a difference of two phases measured at the same angle is already free of the propagation term.

== What the Sweep Costs, and How to Read It

- The natural grid is $theta$ in steps of $10 degree$ from $0 degree$ to $50 degree$, crossed with $phi$ in steps of $10 degree$.
  - The azimuth only needs to run from $0 degree$ to $90 degree$: the cell has $180 degree$ periodicity in $phi$ and mirror symmetry within the quadrant.
  - That is about $51$ solves per cell at roughly $10$~s each, so under ten minutes per cell.
- The cost is driven by the number of cells, not by the number of angles.
  - If the aperture needs on the order of a thousand cells, the per-cell design cannot include an angular sweep.
  - The sweep is therefore run once over a representative set of geometries and turned into a model, not repeated for every cell.
- Interpolation has to be done on the complex reflection coefficient, not on the wrapped phase.
  - Interpolating the phase of $S$ across a $360 degree$ wrap produces discontinuities that no amount of grid refinement fixes.
  - Interpolating the real and imaginary parts, or equivalently fitting the difference from the normal-incidence value, does not have this problem.
- Everything in this section rests on the local-periodicity approximation.
  - Each cell is simulated as though it sat in an infinite array, so what the sweep delivers is per-cell angular robustness.
  - It does not deliver a radiation pattern, and the pattern still has to be assembled from the full aperture.
- One caveat about the simulation setup itself: the frozen-mesh check was validated at normal incidence only.
  - Whether the mesh floor stays below tolerance when the ports are tilted is not established yet.
  - #TODO repeat the mesh-floor gate at the largest incidence angle.

== Acceptance Targets

- Targets should be fixed before the sweep is run, so that the answer is not chosen after seeing it.
  - $Delta phi$ within $90 degree plus.minus 10 degree$, which corresponds to an axial ratio of about $1.5$~dB.
  - A phase drift with standard deviation below $20 degree$ to $30 degree$, which corresponds to a gain loss of $0.5$~dB to $2$~dB across the aperture @Nayeri2018.
- With those targets, the result is one of two outcomes, and both are useful.
  - If the drift stays inside them, a design made at normal incidence is good enough, and this is a paragraph rather than a chapter.
  - If it does not, the surrogate has to gain $theta$ and $phi$ as inputs and the design has to become angle-aware, which is a chapter rather than a paragraph.
- Either way the honest statement is that the normal-incidence design is a necessary step and not a sufficient one.

#pagebreak()

#v(2em)
#bibliography("bibliography.bib", style: "ieee")

