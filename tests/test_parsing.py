from bakibot.parsing import LAIN, MAKAN, MINYAK, guess_category, parse_amount, parse_log


def test_parse_log_variants():
    assert parse_log("8").category == MAKAN
    assert parse_log("rm8.50").amount == 8.5
    e = parse_log("makan 12 nasi kandar")
    assert (e.amount, e.category, e.note) == (12, MAKAN, "nasi kandar")
    assert parse_log("m 20").category == MINYAK
    assert parse_log("lain 15 buku").category == LAIN
    assert parse_log("hello") is None
    assert parse_log("0") is None
    assert parse_log("20 petronas").category == MINYAK  # keyword in the note


def test_parse_amount():
    assert parse_amount("RM12.50") == 12.5
    assert parse_amount("12,50") == 12.5
    assert parse_amount("abc") is None


def test_guess_category():
    assert guess_category("PETRONAS JLN UNIVERSITI") == MINYAK
    assert guess_category("Kafe Mak Cik") == MAKAN

