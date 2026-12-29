# AeroTrack: Drone-Tracking Pan-Tilt Camera



![](media/tracking.mp4)



AeroTrack is a 3D-printed camera turret that recognizes a quadcopter and turns to follow it. A custom-trained YOLO26n model finds the drone in live webcam video, and a feedback controller sends servo angles to an Arduino Uno. I was already building a drone, and this project combined two of my interests: control engineering and computer vision.

## How it works

1. **Detect:** YOLO26n finds drones in each frame. Detections below 0.6 confidence are ignored.
2. **Track:** BoT-SORT gives each drone an ID, and the turret locks onto one of them.
3. **Control:** the distance from the image center to the drone is turned into a change of servo angle. A 25-pixel deadzone reduces jitter.
4. **Move:** the angles are sent to the Arduino over USB serial, and the turret turns.

Detection and tracking take about 30 ms per frame on an RTX 4060 Ti, or roughly 30 FPS.

> **Status:** pan tracking works. The tilt angle is calculated and sent, but the Arduino program does not drive the tilt servo (the 3d-printed servo horn gear wore off instantly).

## Hardware


![The 3D-printed turret and webcam](media/turret.jpg)


- 3D-printed turret, modified from the [MG996R Pan Tilt Camera Turret](https://www.printables.com/model/1770441-mg996r-pan-tilt-camera-turret)
- Arduino Uno and USB webcam
- Pan servo: Hitec HS-805BB+ (pin 9)
- Tilt servo: Hitec HS-645MG (pin 10)
- Separate adjustable power supply, sharing a common ground with the Arduino




## Training

The pretrained YOLO26n model was fine-tuned for a single class, `drone`, in three stages:

1. 50 epochs on a small public drone dataset
2. 50 epochs on a larger dataset of 9,376 images
3. 20 epochs with 262 drone-free images of my room added, to reduce false positives

## Results

| Final model | Images | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|---|
| Test set | 455 | 0.953 | 0.950 | 0.963 | 0.737 |

- **Fewer false positives:** on 60 held-out images of my room, false detections at 0.6 confidence fell from 39 images to 0 after the third stage.
- **Near-duplicates:** 253 of the 455 test images are nearly identical to training or validation images, so the test score is somewhat optimistic. Without them, the second-stage model still reached 0.950 precision and 0.951 recall.
- **My own drone (second-stage model):** tracked in 310 of 311 frames in flight with a fixed camera, and in 376 of 467 frames when held in hand with a moving camera.

## Next steps

- Replace the 3d-printed tilt-servo horn with more durable one
- Measure the tracking error at different flight speeds and tune the gains
- Add more drone-free images and close-ups of my own drone to the training data

## Credits

- [Ultralytics YOLO](https://github.com/ultralytics/ultralytics)
- [drone dataset](https://universe.roboflow.com/marwas-workspace-i35pn/drone-nk5ut), Roboflow Universe, CC BY 4.0
- [UAVs dataset](https://app.roboflow.com/leevi-lehtinen/uavs-vqpqt-2kjhd/1), Roboflow, CC BY 4.0
