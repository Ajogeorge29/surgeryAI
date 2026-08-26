from surgeryai.data import normalize_label, task_at


def test_normalize_label() -> None:
    assert normalize_label(" Suturing ") == "suturing"
    assert normalize_label("") == "other"


def test_task_at_and_gap() -> None:
    rows = [{"start_part": "1", "start_time": "2.0", "stop_part": "1", "stop_time": "4.0", "groundtruth_taskname": "Suturing"}]
    assert task_at(rows, 1, 3.0) == "suturing"
    assert task_at(rows, 1, 5.0) == "other"

