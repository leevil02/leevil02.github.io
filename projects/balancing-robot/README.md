# MinSeg Balancing Robot
![](media/balancing.mp4)

Modelling and control of a two-wheeled self-balancing robot (MinSeg, Arduino Mega 2560) in MATLAB/Simulink. The best balancing performance was achieved with an **LQR controller combined with a Kalman filter**.

Project for the course *ELEC-E8101 Digital and Optimal Control* at Aalto University, 2025/2026. Thus, no code or results is shared.

## Overview

The robot is an inverted pendulum on wheels: it is unstable and falls over unless the motors continuously correct its tilt. The project covers the full control design process:

1. Derive the equations of motion of the body, wheels and DC motors
2. Linearize them around the upright equilibrium
3. Design controllers from the transfer function (PID) and state-space (state feedback) models
4. Calibrate the sensors, then deploy and test on the real robot

## Model

The equations of motion, linearized around $\theta_b = 0$, are:

```math
(I_b + m_b l_b^2)\,\ddot{\theta}_b = m_b l_b g\,\theta_b - m_b l_b\,\ddot{x}_w + \frac{2K_t}{R_m} v_m + \left(\frac{2K_e K_t}{R_m} + b_f\right)\left(\frac{\dot{x}_w}{l_w} - \dot{\theta}_b\right)
```

```math
\left(\frac{I_w}{l_w} + l_w m_b + l_w m_w\right)\ddot{x}_w = -m_b l_b l_w\,\ddot{\theta}_b - \frac{2K_t}{R_m} v_m - \left(\frac{2K_e K_t}{R_m} + b_f\right)\left(\frac{\dot{x}_w}{l_w} - \dot{\theta}_b\right)
```

Here $x_w$ is the wheel position, $\theta_b$ the body tilt angle and $v_m$ the motor voltage (the control input). The model assumes flat ground, no wheel slip, and negligible air friction and motor inductance.

<details>
<summary>Physical parameters</summary>

| Symbol | Description | Value |
|---|---|---|
| $g$ | Gravitational acceleration | 9.8 m/s² |
| $m_b$ | Body mass (with batteries) | 0.463 kg |
| $l_b$ | Wheel center to body center of mass | 0.113 m |
| $I_b$ | Body moment of inertia (with batteries) | 0.00767 kg·m² |
| $m_w$ | Wheel mass | 0.026 kg |
| $l_w$ | Wheel radius | 0.021 m |
| $I_w$ | Wheel moment of inertia | 5.73 × 10⁻⁶ kg·m² |
| $R_m$ | Motor resistance | 4.4 Ω |
| $K_e$ | Back-EMF constant | 0.444 V·s/rad |
| $K_t$ | Motor torque constant | 0.47 N·m/A |
| $b_f$ | Friction coefficient | 0 |

</details>

## Best result: LQR + Kalman filter

- **LQR** computes the state-feedback gain that minimizes a quadratic cost, trading off state deviations against motor voltage.
- **Kalman filter** estimates the robot's state from noisy sensor measurements using the linearized model.

The LQR acts on the estimated state:

```math
v_m = -K\hat{x}, \qquad x = \begin{bmatrix} x_w & \dot{x}_w & \theta_b & \dot{\theta}_b \end{bmatrix}^T
```

## Acknowledgements

The robot model, parameters and lab instructions come from the ELEC-E8101 *Digital and Optimal Lab Book* (version 2024.0).
