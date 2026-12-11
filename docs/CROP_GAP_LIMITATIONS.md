# Crop-gap prototype limitations

- YOLO11n detects plant instances; it is not trained to detect crop gaps directly.
- The gap engine estimates suspicious spacing from detected plant centers.
- Missed detections, duplicate detections, irregular planting, weeds, image perspective, and row curvature can create false candidates.
- Spacing values are in pixels. They are not meters without calibrated ground sampling distance and appropriate geometric correction.
- Coordinates are image coordinates, not GPS coordinates.
- Review labels are not agronomic severity classifications.
- The current validation set used tiles from only two original images. It is not sufficient for strong generalization claims.
- Before research claims, create independent field-level train/validation/test splits and ground-truth crop-gap annotations.
