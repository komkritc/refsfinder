# Literature Review Notes

*Generated: 2026-11-29 10:23:15*

**Total Papers:** 3

**Filtered:** Only papers with abstracts included

---

## 1. Real-time Occupancy Detection and Tracking for HVAC Control in an Office Building

**Authors:** Jun-Sub Kim, Sun Ho Kim, Moon Hyeun Jun

**Year:** 2025

**Journal:** Building Simulation Conference proceedings

**Citations:** 1

**DOI:** [https://doi.org/10.26868/25222708.2025.1472](https://doi.org/https://doi.org/10.26868/25222708.2025.1472)

**Keywords:** HVAC, Computer science, Schedule, Inefficiency, Key (lock), occupancy detection

**Abstract:**

The efficient management of energy in office buildings is contingent upon the accurate real-time detection of occupancy. Conventional HVAC systems, often reliant on fixed schedules, struggle with inefficiency due to a mismatch with actual occupancy. While vision-based systems offer a promising solution, relying on detection-only models is insufficient, as they fail to provide reliable counts due to significant tracking errors like ID fragmentation. To address this specific limitation, this study proposes and validates an integrated detection and tracking framework based on YOLOv8 and DeepSORT.The proposed framework’s key strength is its superior performance in maintaining consistent occupant IDs. This capability overcomes the critical issue of ID fragmentation, which is a common failure in detection-only approaches. A case-study analysis demonstrated this stability: for 113 unique individuals, our framework assigned only 125 IDs, whereas a YOLO-only model generated 867. This tracking stability directly translates to superior counting accuracy, with the proposed system achieving a Mean Absolute Error (MAE) of 4.84, a clear improvement over the 42.05 MAE from the YOLO-only baseline. Furthermore, the framework addresses privacy concerns by leveraging YOLOv8's instance segmentation capability to generate a precise pixel-level mask for each person, obscuring their appearance while preserving the silhouette essential for tracking.The practical impact of this data was validated by integrating it into an EnergyPlus building simulation. The resulting real-time load schedule demonstrated a more stable and accurate load prediction, significantly reducing the average and maximum hourly errors compared to a conventional fixed schedule. This study thus establishes a validated, end-to-end framework for demand-driven HVAC optimization, providing the reliable, privacy-preserving data necessary to move beyond inefficient, static schedules and enable advanced, responsive control strategies.

**AI Summary:**

> The efficient management of energy in office buildings is contingent upon the accurate real-time detection of occupancy Keywords: HVAC, Computer science, Schedule.

---

## 2. Modified Lightweight YOLO v8 Model for Fast and Precise Indoor Occupancy Detection

**Authors:** Hanyuan Zhang, Luyan Liu, Jingxue Bi et al.

**Year:** 2025

**Journal:** Applied Sciences

**Citations:** 3

**DOI:** [https://doi.org/10.3390/app16010335](https://doi.org/https://doi.org/10.3390/app16010335)

**Keywords:** Occupancy, Computer science, Software deployment, Boosting (machine learning), Real-time computing, indoor occupancy detection

**Abstract:**

Fast and accurate indoor occupancy detection is critical for energy efficiency and emergency rescue in the fields of smart building and indoor positioning. However, existing image-based indoor occupancy detection models often neglect small human targets and suffer from large parameters, compromising detection accuracy, real-time performance, and deployment on resource-constrained devices. To address these issues, this study proposes a modified lightweight indoor occupancy detection model based on YOLO v8. Firstly, a patch expanding layer is added to the neck of the YOLO v8 model for reshaping the feature maps of adjacent dimensions into higher-resolution feature maps. Secondly, the standard convolution in the original neck is replaced with the GSConv, boosting the non-linear representation by adding DSC layers and a shuffle operation, efficiently preserving hidden connections between channels. Additionally, the VoV-GSCSP in the neck is designed to adopt one-shot aggregation with GS bottlenecks based on GSConv, followed by a cross-stage partial network module. Experiments on the SCUT-HEAD dataset show the modified lightweight YOLO v8 reduces parameters by 9.3% and computational complexity by 8.6%, while increasing mAP50 by 1.4% compared to the baseline. The proposed model can detect indoor occupancy in a fast and precise manner.

**AI Summary:**

> Fast and accurate indoor occupancy detection is critical for energy efficiency and emergency rescue in the fields of smart building and indoor positioning Keywords: Occupancy, Computer science, Software deployment.

---

## 3. Enhancing Energy Efficiency in Commercial Office Buildings: A Smart IoT and Machine Vision Approach

**Authors:** Sushrut Madhav Patankar, Raju Kumar Swami, Sameer Suresh Nanivadekar

**Year:** 2024

**Journal:** World Conference on Communication & Computing (WCONF)

**Citations:** 6

**DOI:** [https://doi.org/10.1109/wconf61366.2024.10691999](https://doi.org/https://doi.org/10.1109/wconf61366.2024.10691999)

**Keywords:** Efficient energy use, Internet of Things, Computer science, Machine vision, Architectural engineering, commercial office buildings

**Abstract:**

Commercial office buildings often waste substantial energy due to the inefficient use of HVAC and lighting systems. This paper introduces an innovative Internet of Things (IoT) and Machine Vision-based system to combat this issue and improve energy efficiency. The system combines real-time occupancy detection using the You Only Look Once (YOLO) object detection method with CCTV footage obtained through the ESP32 cam module. Additionally, machine vision technology evaluates ambient light conditions. Leveraging the gathered occupancy and lighting data, the system autonomously controls lighting and employs a novel algorithm to regulate HVAC activation for cooling, factoring in indoor and outdoor temperatures. Our approach achieved an impressive accuracy rate of 96.31%. Specifically designed for office environments where occupants typically prioritize energy conservation less, this system offers a discreet solution that dynamically adjusts to real-time occupancy patterns. By implementing this system, commercial buildings have the potential to reduce energy consumption while ensuring occupant comfort is maintained significantly.

**AI Summary:**

> Commercial office buildings often waste substantial energy due to the inefficient use of HVAC and lighting systems Keywords: Efficient energy use, Internet of Things, Computer science.

---

