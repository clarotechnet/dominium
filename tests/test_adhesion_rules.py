import unittest
from adhesion_rules import check_productive_order, imperium_code, optional_accessory, service_role


class AdhesionRuleTests(unittest.TestCase):
    def test_substitutions_and_pass_through(self):
        expected = {"102": ["126","127"], "206":["134"], "203":["217"], "205":["209"],
                    "305":["316"], "537":["471","476"], "570":["473"],
                    "505":[*map(str,range(500,510)),"584"], "516":["582","590"],
                    "400":["400"], "533":["533"], "409":["409"]}
        for target, sources in expected.items():
            for source in sources:
                self.assertEqual(imperium_code(source), target)
                self.assertEqual(imperium_code(target), target)

    def test_accessories(self):
        for label in ["Fonte", "123_CABO HDMI", "controle remoto", "pilhas"]:
            self.assertTrue(optional_accessory(label))
        self.assertFalse(optional_accessory("CABO RG6"))

    def test_equipment_by_service(self):
        emta = [{"serial":"112233445566","type":"emta"}]
        decoder = [{"serial":"111122223333","type":"decoder"}]
        old = [{"serial":"999988887777","type":"decoder"}]
        for service, installed, removed in [
            ("Adesão assinatura",[],[]), ("Adesão Virtua",emta,[]),
            ("Adesão digital",decoder,[]), ("Base entrega streaming",decoder,[]),
            ("Mudança de pacote DIGITAL",decoder,old), ("Mudança de endereço",[],[]),
            ("Instalar ponto VIRTUA",emta,[]), ("Modernização WI-FI",emta,[]),
            ("Instalação WIFI MESH",[{"type":"mesh","serial":"TEST1234"}],[]),
            ("Envio de chip",[{"type":"chip","serial":"89550000000000000009"}],[]),
        ]:
            check_productive_order(service,"409",installed,removed,[])
        check_productive_order("Portabilidade","409",[],[],[],shared_emta=True)
        for service,code,installed,removed in [
            ("Adesão assinatura","400",[],[]), ("Mudança de pacote DIGITAL","409",decoder,[]),
            ("Mudança de pacote DIGITAL","409",decoder,decoder), ("Base entrega streaming","409",emta,[]),
            ("Envio de chip","706",[{"type":"chip","serial":"1234"}],[]),
            ("Instalar ponto VOIP","409",[],[]),
        ]:
            with self.assertRaises(ValueError):
                check_productive_order(service,code,installed,removed,[])


    def test_portabilidade_aliases(self):
        for service in ("INSTALAR PONTO PORTABILIDADE", "INST PTO PORTAB", "21 - INST PTO PORTAB"):
            self.assertEqual(service_role(service), "phone")
            for materials in ([], [{"code": "22026189", "quantity": 1}]):
                check_productive_order(service, "409", [], [], materials, shared_emta=True)
                with self.assertRaises(ValueError):
                    check_productive_order(service, "409", [], [], materials)
        self.assertEqual(service_role("RETIRAR PTO PORTAB"), "")

    def test_technical_visit_codes(self):
        check_productive_order("VISITA TECNICA VIRTUA","558",[],[],[])
        for code in ["516","518"]:
            new=[{"type":"emta","serial":"AABBCCDDEEFF"}]
            old=[{"type":"emta","serial":"CCDDEEFFAABB"}]
            check_productive_order("VISITA TECNICA VIRTUA",code,new,old,[])
            with self.assertRaises(ValueError):
                check_productive_order("VISITA TECNICA VIRTUA",code,new,[],[])
