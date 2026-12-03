"""Final names of the files a ticket shows: the original email and numbered attachments."""

import pytest

from commons.bmc.attachment_names import final_names


def test_original_email_and_numbered_attachments_keep_their_extension() -> None:
    names = ['correo_original.eml', 'captura.PNG', 'informe.PDF', 'otro.tar.gz']
    assert final_names(names) == ['mensajeOriginal.eml', 'adjunto_1.png', 'adjunto_2.pdf', 'adjunto_3.gz']


def test_numbering_follows_the_given_order_not_the_original_names() -> None:
    assert final_names(['z.docx', 'a.xlsx']) == ['adjunto_1.docx', 'adjunto_2.xlsx']


def test_another_eml_is_a_normal_numbered_attachment() -> None:
    assert final_names(['correo_original.eml', 'reenviado.eml']) == ['mensajeOriginal.eml', 'adjunto_1.eml']


@pytest.mark.parametrize('name', ['sin_extension', 'termina_en_punto.'])
def test_name_without_extension_is_numbered_without_one(name: str) -> None:
    assert final_names([name]) == ['adjunto_1']


def test_empty_list() -> None:
    assert final_names([]) == []
