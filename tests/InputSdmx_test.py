from xml.etree import ElementTree as ET

import pytest
import sdg


@pytest.fixture
def dsd(tmp_path):
    path = tmp_path / 'structure.xml'
    path.write_text("""
    <Structure xmlns:s="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure">
      <Structures>
        <s:Codelists>
          <s:Codelist id="CL_UNUSED"><s:Code id="X"/></s:Codelist>
          <s:Codelist id="CL_FREQ" agencyID="OTHER" version="1.0">
            <s:Code id="A"><Name xml:lang="en">Wrong agency</Name></s:Code>
          </s:Codelist>
          <s:Codelist id="CL_FREQ" agencyID="NSO" version="1.0">
            <s:Code id="A"><Name xml:lang="en">Annual</Name></s:Code>
          </s:Codelist>
        </s:Codelists>
        <s:Concepts>
          <s:Concept id="FREQ"><Name xml:lang="en">Frequency</Name></s:Concept>
        </s:Concepts>
        <s:DataStructures>
          <s:DataStructure id="DSD">
            <s:DataStructureComponents>
              <s:DimensionList>
                <s:Dimension id="FREQ">
                  <s:ConceptIdentity><Ref id="FREQ"/></s:ConceptIdentity>
                  <s:LocalRepresentation>
                    <s:Enumeration><Ref id="CL_FREQ" agencyID="NSO" version="1.0"/></s:Enumeration>
                  </s:LocalRepresentation>
                </s:Dimension>
              </s:DimensionList>
            </s:DataStructureComponents>
          </s:DataStructure>
        </s:DataStructures>
      </Structures>
    </Structure>
    """)
    return str(path)


def test_only_referenced_codelists_are_imported(dsd):
    data = sdg.inputs.InputSdmx(dsd=dsd)
    assert data.get_dimension_value_name('FREQ', 'A') == 'Annual'
    assert [code.get('id') for code in data.get_codes('CL_FREQ')] == ['A']
    assert data.get_codes('CL_UNUSED') == []
    assert data.get_code('CL_UNUSED', 'X') is None


def test_translations_use_the_same_codelist(dsd):
    translations = sdg.translations.TranslationInputSdmx(source=dsd)
    translations.execute()
    assert translations.translations['en']['FREQ'] == {'FREQ': 'Frequency', 'A': 'Annual'}


@pytest.mark.parametrize('reference', [{}, {'id': 'CL_FREQ', 'version': '2.0'}])
def test_missing_codelist_keeps_the_concept_name(dsd, reference):
    message = ET.parse(dsd)
    message.find(".//Ref[@id='CL_FREQ']").attrib = reference
    message.write(dsd)
    translations = sdg.translations.TranslationInputSdmx(source=dsd)
    translations.execute()
    assert translations.translations['en']['FREQ'] == {'FREQ': 'Frequency'}
    assert sdg.inputs.InputSdmx(dsd=dsd).get_dimension_value_name('FREQ', 'A') == 'A'


def test_conflicting_codelist_references_are_rejected(dsd):
    message = ET.parse(dsd)
    components = message.find('.//{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure}DataStructureComponents')
    components.append(ET.fromstring("""
        <AttributeList><Attribute id="OTHER_FREQ"><LocalRepresentation>
          <Enumeration><Ref id="CL_FREQ" agencyID="OTHER"/></Enumeration>
        </LocalRepresentation></Attribute></AttributeList>
    """))
    message.write(dsd)
    with pytest.raises(ValueError, match='Ambiguous SDMX codelist ID: CL_FREQ'):
        sdg.inputs.InputSdmx(dsd=dsd)


def test_multiple_dsds_are_rejected(tmp_path):
    path = tmp_path / 'multiple.xml'
    path.write_text('<Structure><DataStructures><DataStructure id="A"/>'
                    '<DataStructure id="B"/></DataStructures></Structure>')
    with pytest.raises(ValueError, match='multiple data structure definitions'):
        sdg.inputs.InputSdmx(dsd=str(path))
    with pytest.raises(ValueError, match='multiple data structure definitions'):
        sdg.translations.TranslationInputSdmx(source=str(path)).execute()


def test_missing_dsd_is_rejected(tmp_path):
    path = tmp_path / 'empty.xml'
    path.write_text('<Structure><DataStructures/></Structure>')
    with pytest.raises(ValueError, match='no data structure definition'):
        sdg.inputs.InputSdmx(dsd=str(path))
