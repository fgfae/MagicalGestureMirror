import cv2
import mediapipe as mp
import time
import socket
import json

class GestureController:
    def __init__(self):
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7,
            max_num_hands=1
        )
        self.mp_draw = mp.solutions.drawing_utils
        
        # Gesture detection variables
        self.prev_x = None
        self.prev_time = None
        self.gesture_threshold = 100  # pixels
        self.time_threshold = 0.5  # seconds
        self.cooldown = 1.0  # seconds between gestures
        self.last_gesture_time = 0
        
        # Socket for communication with MagicMirror
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.mm_address = ('localhost', 8080)
        
    def send_gesture(self, gesture):
        """Send gesture command to MagicMirror"""
        try:
            message = json.dumps({'gesture': gesture})
            self.sock.sendto(message.encode(), self.mm_address)
            print(f"Sent gesture: {gesture}")
        except Exception as e:
            print(f"Error sending gesture: {e}")
    
    def detect_swipe(self, hand_landmarks, frame_width):
        """Detect horizontal swipe gestures"""
        current_time = time.time()
        
        # Get the x-coordinate of the wrist
        wrist = hand_landmarks.landmark[0]
        current_x = wrist.x * frame_width
        
        # Initialize on first detection
        if self.prev_x is None:
            self.prev_x = current_x
            self.prev_time = current_time
            return None
        
        # Check if enough time has passed since last gesture
        if current_time - self.last_gesture_time < self.cooldown:
            self.prev_x = current_x
            self.prev_time = current_time
            return None
        
        # Calculate movement
        dx = current_x - self.prev_x
        dt = current_time - self.prev_time
        
        gesture = None
        
        # Detect swipe right
        if dx > self.gesture_threshold and dt < self.time_threshold:
            gesture = "SWIPE_RIGHT"
            self.last_gesture_time = current_time
            self.prev_x = None
            self.prev_time = None
            
        # Detect swipe left
        elif dx < -self.gesture_threshold and dt < self.time_threshold:
            gesture = "SWIPE_LEFT"
            self.last_gesture_time = current_time
            self.prev_x = None
            self.prev_time = None
        else:
            # Update tracking position
            self.prev_x = current_x
            self.prev_time = current_time
            
        return gesture
    
    def run(self):
        """Main loop for gesture detection"""
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        print("Gesture Control Started")
        print("Swipe right to go to next page")
        print("Swipe left to go to previous page")
        print("Press 'q' to quit")
        
        while cap.isOpened():
            success, frame = cap.read()
            if not success:
                continue
            
            # Flip frame horizontally for mirror view
            frame = cv2.flip(frame, 1)
            frame_height, frame_width, _ = frame.shape
            
            # Convert to RGB for MediaPipe
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.hands.process(rgb_frame)
            
            # Process hand landmarks
            if results.multi_hand_landmarks:
                for hand_landmarks in results.multi_hand_landmarks:
                    # Draw hand landmarks
                    self.mp_draw.draw_landmarks(
                        frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS
                    )
                    
                    # Detect gesture
                    gesture = self.detect_swipe(hand_landmarks, frame_width)
                    if gesture:
                        self.send_gesture(gesture)
                        cv2.putText(frame, gesture, (10, 50), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            # Display frame (optional - can be disabled for headless operation)
            cv2.imshow('Gesture Control', frame)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        
        cap.release()
        cv2.destroyAllWindows()
        self.sock.close()

if __name__ == "__main__":
    controller = GestureController()
    controller.run()