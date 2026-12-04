# Manual smoke test for the face recognition engine.
#
# Opens the local webcam directly (bypassing Streamlit) and lets you
# capture single frames with SPACE to see recognition results printed to
# the console. Useful for quickly checking that dlib/face_recognition are
# working and that registered student photos are encodable, without
# needing to run the full Streamlit app.
#
# Run with: python test_face.py

import cv2

from utils.face_engine import get_known_encodings, recognize_faces_in_frame


def main():
    print("Loading known faces from registered students...")
    known_encodings, skipped = get_known_encodings()
    print(f"Loaded {len(known_encodings)} known face(s).")

    if skipped:
        print(f"Skipped {len(skipped)} student(s) with no detectable face: {skipped}")

    camera = cv2.VideoCapture(0)

    if not camera.isOpened():
        print("ERROR: Could not open camera. Check that it's connected and not in use.")
        return

    print("Press SPACE to capture and recognize a frame. Press Q to quit.")

    while True:
        success, frame = camera.read()

        if not success:
            print("ERROR: Failed to read from camera.")
            break

        cv2.imshow("Face Recognition Test - SPACE to capture, Q to quit", frame)
        key = cv2.waitKey(1) & 0xFF

        if key == ord(" "):
            results = recognize_faces_in_frame(frame, known_encodings)

            if not results:
                print("No face detected in this frame.")
            else:
                for result in results:
                    if result["student_id"]:
                        print(
                            f"Match: student_id={result['student_id']} "
                            f"confidence={result['confidence']}%"
                        )
                    else:
                        print("Unknown Person")

        if key == ord("q"):
            break

    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
