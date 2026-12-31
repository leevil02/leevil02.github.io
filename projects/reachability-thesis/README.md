# Set Propagation Techniques for Reachability Analysis

A bachelor's thesis comparing methods that compute every state a dynamical system can reach, which is used to verify that safety-critical systems stay safe in all possible scenarios.

Bachelor's thesis in Electrical Engineering, Aalto University, 2025.


![Reachable set of an RLC circuit growing step by step, with 40 simulated paths inside it](media/reachable-set.gif)

The animation shows an RLC circuit from the thesis. The square holds every possible starting state, the blue shapes are the computed reachable set, and the dark lines are simulations. The set never touches the unsafe region, so no starting state or allowed input can push the capacitor over the example limit of 5.5 V.

## Why not just simulate?

A simulation checks one scenario at a time, so an unsafe one can be missed. Reachability analysis covers all of them at once. The exact reachable set can almost never be computed, so it is replaced with a slightly larger set that is guaranteed to contain it. If that larger set is safe, so is the system.

This is useful for autonomous vehicles, aircraft guidance, robots and medical devices.

## How set propagation works

Instead of following single points, the algorithm moves a whole set of states forward one short time step at a time. For a linear system, each new set comes from the previous one:

$$\mathcal{H}_{i+1} = e^{A\tau}\,\mathcal{H}_i \oplus U$$

Over one time step $\tau$, the matrix exponential moves the set according to the system dynamics. The Minkowski sum $\oplus$ then enlarges it by $U$, which covers every possible input. The union of all the sets is the reachable set.

### Choosing a shape

The sets are stored as geometric shapes, and the choice affects both speed and accuracy. Zonotopes are popular for linear systems because the two operations above are cheap with them. Nonlinear systems bend the sets, so non-convex shapes such as polynomial zonotopes fit better.

![Six of the set representations covered in the thesis](media/set-representations.png)

### The wrapping effect

If every step adds a small error, the next step enlarges that error too, and the set can grow far beyond the real one. Below, a rotating and shrinking square is put in a new upright box at every step. The boxes soon grow, although the real set keeps getting smaller.

![The wrapping effect: small errors add up when each step starts from the previous approximation](media/wrapping-effect.png)

## Methods compared

| Method | Systems | Idea |
|---|---|---|
| Standard | Linear | Repeats the step above using zonotopes |
| Wrapping-free | Linear | Reorders the computation so that errors don't build up |
| Block decomposition | Linear | Splits a large system into small subsystems |
| Krylov subspace | Linear | Approximates the matrix exponential in a smaller space |
| Conservative linearization | Nonlinear | Linearizes locally and adds the error to the set |
| Conservative polynomialization | Nonlinear | Uses a polynomial approximation and non-convex sets |

All six were run on benchmark systems in MATLAB with the reachability toolbox [CORA](https://cora.in.tum.de).

## Results

**Runtime** is the computation time. **Tightness** compares the width of the simulated states with the width of the computed set, in the direction where they differ most. A value of 1 would be a perfect match.

### Linear systems

![Runtime and tightness of the four linear methods on four systems](media/linear-results.png)

- **Large systems:** on the 270-state space station model, decomposition was about four times faster than the standard method, and Krylov about three times faster. Both were less accurate.
- **Small systems:** the extra work did not pay off. On the 2-state circuit, decomposition and Krylov were the slowest, with no difference in tightness.
- **Most accurate at scale:** the wrapping-free method reached a tightness of 0.95 on the space station model.

<details>
<summary>All numbers for the linear systems</summary>

| System | States | Method | Runtime (s) | Tightness |
|---|---|---|---|---|
| RLC circuit | 2 | Standard | 6.1 | 0.17 |
|  |  | Wrapping-free | 8.9 | 0.17 |
|  |  | Decomposition | 22.1 | 0.17 |
|  |  | Krylov | 24.0 | 0.17 |
| Building | 48 | Standard | 1.7 | 0.71 |
|  |  | Wrapping-free | 2.9 | 0.67 |
|  |  | Decomposition | 1.5 | 0.31 |
|  |  | Krylov | 9.7 | 0.48 |
| 3D heat model | 125 | Standard | 15.7 | 0.27 |
|  |  | Wrapping-free | 14.7 | 0.29 |
|  |  | Decomposition | 9.5 | 0.27 |
|  |  | Krylov | 7.4 | 0.27 |
| Space station | 270 | Standard | 15.3 | 0.85 |
|  |  | Wrapping-free | 13.1 | 0.95 |
|  |  | Decomposition | 3.68 | 0.79 |
|  |  | Krylov | 4.61 | 0.78 |

</details>

The 3D heat model can be made larger by dividing the block into more parts, which shows how each method scales:

![Runtime on the 3D heat model as the number of states grows](media/heat-scaling.png)

### Nonlinear systems

![Runtime and tightness of the two nonlinear methods on four systems](media/nonlinear-results.png)

<details>
<summary>All numbers for the nonlinear systems</summary>

| System | States | Method | Runtime (s) | Tightness |
|---|---|---|---|---|
| Van der Pol | 2 | Linearization | 6.21 | 0.14 |
|  |  | Polynomialization | 39.73 | 0.52 |
| Brusselator | 2 | Linearization | 2.76 | 0.42 |
|  |  | Polynomialization | 14.52 | 0.63 |
| Rössler | 3 | Linearization | 8.32 | 0.43 |
|  |  | Polynomialization | 31.45 | 0.70 |
| Genetic oscillator | 9 | Linearization | 6.06 | 0.06 |
|  |  | Polynomialization | 47.07 | 0.34 |

</details>

Polynomialization was more accurate on every system, but took about four to eight times longer. The difference is easy to see on the Van der Pol oscillator, where the light blue linearization result spreads far from the simulations:

![Reachable sets of the Van der Pol oscillator](media/van-der-pol.png)

On the Brusselator, a model of an oscillating chemical reaction, the two results are closer to each other:

![Reachable sets of the Brusselator: the full 6 seconds, and a close-up of the end](media/brusselator.png)

### Conclusion

No method was best at everything. Decomposition and Krylov suit large linear systems when speed matters, while the standard and wrapping-free methods are usually tighter. For nonlinear systems, the choice is between fast linearization and accurate polynomialization.

### Limitations

- The linear methods were tuned by hand, and their results depend on settings such as the time step. The nonlinear methods used adaptive tuning.
- Tightness is measured against simulations, because the exact reachable sets are not known.
- Linear and nonlinear systems were run on different computers, so their runtimes should not be compared with each other.

## Main sources

- Girard, *Reachability of uncertain linear systems using zonotopes* (2005): standard method
- Girard, Le Guernic and Maler, *Efficient computation of reachable sets of linear time-invariant systems with inputs* (2006): wrapping-free method
- Bogomolov et al., *Reach set approximation through decomposition with low-dimensional sets and high-dimensional matrices* (2018): block decomposition
- Althoff, *Reachability analysis of large linear systems with uncertain inputs in the Krylov subspace* (2019): Krylov method
- Althoff, Stursberg and Buss, *Reachability analysis of nonlinear systems with uncertain parameters using conservative linearization* (2008): linearization
- Althoff, *Reachability analysis of nonlinear systems using conservative polynomialization and non-convex sets* (2013): polynomialization

The full reference list is in the thesis. The heat model, Van der Pol and Brusselator plots are from the thesis. The animation, the two illustrations and the bar charts were made for this page; the bar charts use the thesis's summary tables.
