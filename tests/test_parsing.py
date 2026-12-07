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



def test_amounts_are_never_cut_short():
    assert parse_log("1,500").amount == 1500  # thousands comma, not RM1.50 with note "0"
    assert parse_log("makan 2,000.50").amount == 2000.5
    assert parse_amount("1,200") == 1200
    assert parse_log("RM 12").amount == 12
    for bad in ("99999999", "12.555", "1e9", "12.5.5", "12rm", "-5", "NaN"):
        assert parse_log(bad) is None, bad
    assert parse_log("12 50").note == "50"  # a space still starts the note
