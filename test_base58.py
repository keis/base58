import pytest
from itertools import product
from random import getrandbits
from hamcrest import assert_that, equal_to, calling, raises
from base58 import (
    b58encode, b58decode, b58encode_check, b58decode_check, b58encode_int,
    b58decode_int,
    BITCOIN_ALPHABET,
    XRP_ALPHABET)


BASE45_ALPHABET = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"


@pytest.fixture(params=[BITCOIN_ALPHABET, XRP_ALPHABET, BASE45_ALPHABET])
def alphabet(request) -> str:
    return request.param


def test_simple_encode():
    data = b58encode(b'hello world')
    assert_that(data, equal_to(b'StV1DL6CwTryKyV'))


def test_leadingz_encode():
    data = b58encode(b'\0\0hello world')
    assert_that(data, equal_to(b'11StV1DL6CwTryKyV'))


def test_encode_empty():
    data = b58encode(b'')
    assert_that(data, equal_to(b''))


def test_simple_decode():
    data = b58decode('StV1DL6CwTryKyV')
    assert_that(data, equal_to(b'hello world'))


def test_simple_decode_bytes():
    data = b58decode(b'StV1DL6CwTryKyV')
    assert_that(data, equal_to(b'hello world'))


def test_autofix_decode_bytes():
    data = b58decode(b'StVlDL6CwTryKyV', autofix=True)
    assert_that(data, equal_to(b'hello world'))


def test_autofix_leading_confusable_decode():
    # Leading characters that autofix treats as the zero digit ('1') must be
    # counted as leading-zero bytes, just like a literal leading '1'.
    # '11StV1DL6CwTryKyV' decodes to b'\0\0hello world'; replacing the leading
    # '1's with their confusables 'I' and 'l' must give the same result.
    data = b58decode(b'IlStV1DL6CwTryKyV', autofix=True)
    assert_that(data, equal_to(b'\0\0hello world'))


def test_leadingz_decode():
    data = b58decode('11StV1DL6CwTryKyV')
    assert_that(data, equal_to(b'\0\0hello world'))


def test_leadingz_decode_bytes():
    data = b58decode(b'11StV1DL6CwTryKyV')
    assert_that(data, equal_to(b'\0\0hello world'))


def test_empty_decode():
    data = b58decode('1')
    assert_that(data, equal_to(b'\0'))


def test_empty_decode_bytes():
    data = b58decode(b'1')
    assert_that(data, equal_to(b'\0'))


def test_check_str():
    data = 'hello world'
    out = b58encode_check(data)
    assert_that(out, equal_to(b'3vQB7B6MrGQZaxCuFg4oh'))
    back = b58decode_check(out)
    assert_that(back, equal_to(b'hello world'))


def test_autofix_check_str():
    data = '3vQB7B6MrGQZaxCuFg4Oh'
    back = b58decode_check(data, autofix=True)
    assert_that(back, equal_to(b'hello world'))


def test_autofix_not_applicable_check_str():
    charset = BITCOIN_ALPHABET.replace(b'x', b'l')
    msg = b'hello world'
    enc = b58encode_check(msg).replace(b'x', b'l').replace(b'o', b'0')
    back = b58decode_check(enc, alphabet=charset, autofix=True)
    assert_that(back, equal_to(msg))


def test_check_failure():
    data = '3vQB7B6MrGQZaxCuFg4oH'
    assert_that(calling(b58decode_check).with_args(data), raises(ValueError))


def test_check_identity(alphabet):
    data = b'hello world'
    out = b58decode_check(
        b58encode_check(data, alphabet=alphabet),
        alphabet=alphabet
    )
    assert_that(out, equal_to(data))


def test_round_trips(alphabet):
    possible_bytes = [b'\x00', b'\x01', b'\x10', b'\xff']
    for length in range(0, 5):
        for bytes_to_test in product(possible_bytes, repeat=length):
            bytes_in = b''.join(bytes_to_test)
            bytes_out = b58decode(
                b58encode(bytes_in, alphabet=alphabet),
                alphabet=alphabet)
            assert_that(bytes_in, equal_to(bytes_out))


def test_simple_integers(alphabet):
    for idx, char in enumerate(alphabet):
        charbytes = bytes([char])
        assert_that(b58decode_int(charbytes, alphabet=alphabet), equal_to(idx))
        assert_that(b58encode_int(idx, alphabet=alphabet), equal_to(charbytes))


def test_large_integer():
    number = 0x111d38e5fc9071ffcd20b4a763cc9ae4f252bb4e48fd66a835e252ada93ff480d6dd43dc62a641155a5  # noqa
    assert_that(b58decode_int(BITCOIN_ALPHABET), equal_to(number))
    assert_that(b58encode_int(number), equal_to(BITCOIN_ALPHABET[1:]))


@pytest.mark.parametrize("number", [-1, -58, -(58 ** 10)])
def test_encode_int_negative(number):
    # negative integers used to loop forever in b58encode_int
    assert_that(
        calling(b58encode_int).with_args(number),
        raises(ValueError, "negative"))


def test_invalid_input():
    data = 'xyz\b'   # backspace is not part of the bitcoin base58 alphabet
    assert_that(
        calling(b58decode).with_args(data),
        raises(ValueError, "Invalid character '\\\\x08'"))


@pytest.mark.parametrize('length', [8, 32, 256, 1024])
def test_encode_random(benchmark, length) -> None:
    data = getrandbits(length * 8).to_bytes(length, byteorder='big')
    encoded = benchmark(lambda: b58encode(data))
    assert_that(b58decode(encoded), equal_to(data))


@pytest.mark.parametrize('length', [8, 32, 256, 1024])
def test_decode_random(benchmark, length) -> None:
    origdata = getrandbits(length * 8).to_bytes(length, byteorder='big')
    encoded = b58encode(origdata)
    data = benchmark(lambda: b58decode(encoded))
    assert_that(data, equal_to(origdata))


@pytest.mark.parametrize('data', ['n', '4h3c6RH'])
def test_too_short_checksum(data) -> None:
    # Verify the correct exception is raised when decoded data is shorter than
    # an accepted checksum
    assert_that(
        calling(b58decode_check).with_args(data),
        raises(ValueError, "Invalid checksum"))


@pytest.mark.parametrize('data', [b'$', b'\0$', b'\0\0$', b'\x06x'])
@pytest.mark.parametrize('as_text', [False, True])
def test_decode_preserves_trailing_space_digits(data, as_text):
    encoded = b58encode(data, alphabet=BASE45_ALPHABET)
    assert encoded.endswith(b' ')
    value = encoded.decode('ascii') if as_text else encoded
    assert b58decode(value, alphabet=BASE45_ALPHABET) == data


@pytest.mark.parametrize('as_text', [False, True])
def test_decode_check_preserves_trailing_space_digit(as_text):
    data = b'1'
    encoded = b58encode_check(data, alphabet=BASE45_ALPHABET)
    assert encoded.endswith(b' ')
    value = encoded.decode('ascii') if as_text else encoded
    assert b58decode_check(value, alphabet=BASE45_ALPHABET) == data


@pytest.mark.parametrize('alphabet', [BITCOIN_ALPHABET, XRP_ALPHABET])
@pytest.mark.parametrize('suffix', [b' ', b'\t\n'])
@pytest.mark.parametrize('as_text', [False, True])
def test_decode_still_ignores_trailing_whitespace(alphabet, suffix, as_text):
    data = b'\0hello world'
    encoded = b58encode(data, alphabet=alphabet) + suffix
    value = encoded.decode('ascii') if as_text else encoded
    assert b58decode(value, alphabet=alphabet) == data


@pytest.mark.parametrize('suffix', [b'\n', b'\r\n', b'\t'])
@pytest.mark.parametrize('as_text', [False, True])
def test_decode_strips_non_alphabet_whitespace_with_space_alphabet(
    suffix, as_text
):
    # BASE45_ALPHABET contains space (' '), so trailing space digits must be
    # preserved while trailing newlines/tabs are still stripped.
    data = b'$'
    encoded = b58encode(data, alphabet=BASE45_ALPHABET)
    assert encoded == b' '
    raw = encoded + suffix
    value = raw.decode('ascii') if as_text else raw
    assert b58decode(value, alphabet=BASE45_ALPHABET) == data
    assert b58decode_int(value, alphabet=BASE45_ALPHABET) == ord('$')

    check_raw = b58encode_check(b'1', alphabet=BASE45_ALPHABET) + suffix
    check_val = check_raw.decode('ascii') if as_text else check_raw
    assert b58decode_check(check_val, alphabet=BASE45_ALPHABET) == b'1'


@pytest.mark.parametrize('ws', [b'\t', b'\n', b'\r', b'\v', b'\f'])
@pytest.mark.parametrize('as_text', [False, True])
def test_decode_preserves_custom_whitespace_alphabet_digits(ws, as_text):
    # Trailing whitespace bytes that belong to a custom alphabet are digits
    # and must not be stripped, while non-alphabet whitespace (like ' ') is.
    alphabet = b'0123456789' + ws
    encoded = b58encode(b'\x0a', alphabet=alphabet)
    assert encoded == ws
    raw = encoded + b' '
    value = raw.decode('ascii') if as_text else raw
    assert b58decode(value, alphabet=alphabet) == b'\x0a'
    assert b58decode_int(value, alphabet=alphabet) == 10

    zero_alphabet = ws + b'0123456789'
    z_raw = ws * 2 + b' '
    z_val = z_raw.decode('ascii') if as_text else z_raw
    assert b58decode(z_val, alphabet=zero_alphabet) == b'\x00\x00'


@pytest.mark.parametrize('suffix', ['\x1c', '\u00a0'])
def test_decode_rejects_non_ascii_or_control_trailing_chars_in_str(suffix):
    # str.rstrip() strips Unicode whitespace and ASCII separators like '\x1c'
    # that bytes.rstrip() rejects; str and bytes inputs must behave the same.
    with pytest.raises(ValueError):
        b58decode('StV1DL6CwTryKyV' + suffix)
    with pytest.raises(ValueError):
        b58decode_int('StV1DL6CwTryKyV' + suffix)
