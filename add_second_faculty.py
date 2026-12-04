# One-time helper: adds a second faculty member to AIMDD (Arti Agrawal
# is already the primary faculty from subjects.csv; this adds Pooja
# Negi as an additional assigned faculty via the subject_faculty table).
#
# Safe to run more than once - duplicate pairings are silently ignored.
#
# Run with: python add_second_faculty.py

from utils.database import get_all_subjects_with_faculty, get_all_faculty, add_subject_faculty


def main():
    subjects = get_all_subjects_with_faculty()
    aimdd = next((s for s in subjects if s["subject_name"] == "AIMDD"), None)

    if aimdd is None:
        print("Could not find a subject named 'AIMDD'. Check data/subjects.csv.")
        return

    faculty = get_all_faculty()
    pooja = next((f for f in faculty if "Pooja" in f[1]), None)

    if pooja is None:
        print("Could not find a faculty member named 'Pooja Negi'. Check data/faculty.csv.")
        return

    add_subject_faculty(aimdd["subject_id"], pooja[0])
    print(f"Added {pooja[1]} as an additional faculty member for AIMDD.")

    updated = get_all_subjects_with_faculty()
    aimdd_updated = next(s for s in updated if s["subject_name"] == "AIMDD")
    print(f"AIMDD now has: {[name for _id, name in aimdd_updated['faculty_list']]}")


if __name__ == "__main__":
    main()
