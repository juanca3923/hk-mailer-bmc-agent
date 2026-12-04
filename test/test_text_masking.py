"""Unit tests for the log masking helpers."""

from commons.text.masking import (
    EMAIL_PLACEHOLDER,
    NAME_PLACEHOLDER,
    PHONE_PLACEHOLDER,
    collapse_to_line,
    mask_contact_data,
    mask_email,
    mask_names,
    mask_ticket_number,
)


def test_mask_email_keeps_first_char_and_domain() -> None:
    assert mask_email('juan.perez@henkia.com') == 'j***@henkia.com'


def test_mask_email_strips_whitespace() -> None:
    assert mask_email('  ana@x.co ') == 'a***@x.co'


def test_mask_email_hides_values_that_are_not_addresses() -> None:
    assert mask_email('no-es-correo') == '***'
    assert mask_email('@dominio.com') == '***'
    assert mask_email('') == '***'


TWO_PHONES = 2


def test_mask_ticket_number_keeps_prefix_and_last_digits() -> None:
    assert mask_ticket_number('INC000000012345') == 'INC***2345'
    assert mask_ticket_number('WO0000000099') == 'WO***0099'


def test_mask_ticket_number_hides_anything_else() -> None:
    assert mask_ticket_number('hola') == '***'
    assert mask_ticket_number('') == '***'


def test_mask_contact_data_replaces_emails_and_phones() -> None:
    text = 'Escriba a ana.perez@henkia.com o llame al +57 300 123 4567 / (601) 555-1234.'

    masked = mask_contact_data(text)

    assert 'ana.perez' not in masked
    assert '4567' not in masked
    assert '555-1234' not in masked
    assert masked.count(EMAIL_PLACEHOLDER) == 1
    assert masked.count(PHONE_PLACEHOLDER) == TWO_PHONES


def test_mask_contact_data_keeps_ticket_numbers_and_short_numbers() -> None:
    text = 'El ticket INC000000012345 pasó a 3 pasos en 2026.'

    assert mask_contact_data(text) == text


def test_mask_names_hides_each_known_word_ignoring_case_and_accents_of_the_text() -> None:
    masked = mask_names('Lo atendió JUAN Pérez, gracias juan.', ['Juan Pérez'])

    assert masked == f'Lo atendió {NAME_PLACEHOLDER} {NAME_PLACEHOLDER}, gracias {NAME_PLACEHOLDER}.'


def test_mask_names_ignores_short_words_and_empty_names() -> None:
    text = 'Se envió de la mesa a Ana.'

    assert mask_names(text, ['de la', '', '  ']) == text


def test_mask_names_does_not_cut_longer_words() -> None:
    assert mask_names('Juanita y Juan', ['Juan']) == f'Juanita y {NAME_PLACEHOLDER}'


def test_collapse_to_line_joins_lines_and_truncates() -> None:
    assert collapse_to_line('uno\n\n  dos\ttres', 100) == 'uno dos tres'
    assert collapse_to_line('abcdefghij', 5) == 'abcd…'
    assert collapse_to_line('abc', 5) == 'abc'
