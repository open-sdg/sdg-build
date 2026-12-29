from sdg.helpers import files
import sdmx
import os
from xml.etree import ElementTree as ET
from io import StringIO
import pandas as pd

cache = {}

def get_dsd_url():
    """Returns the remote URL to the global SDMX DSD for the SDGs."""
    return 'https://registry.sdmx.org/ws/public/sdmxapi/rest/datastructure/IAEG-SDGs/SDG/latest/?format=sdmx-2.1&detail=full&references=children'


def get_sdmx_message(path=None, request_params=None):
    if path is None:
        path = get_dsd_url()
    if path in cache and 'get_sdmx_message' in cache[path]:
        return cache[path]['get_sdmx_message']
    if path.startswith('http'):
        filename = 'SDG_MESSAGE.xml'
        files.download_remote_file(path, filename)
        msg = sdmx.read_sdmx(filename)
        os.remove(filename)
    else:
        msg = sdmx.read_sdmx(path)
    if path not in cache:
        cache[path] = {}
    cache[path]['get_sdmx_message'] = msg
    return msg


def get_dsd(path=None, request_params=None):
    if path is None:
        path = get_dsd_url()
    if path in cache and 'get_dsd' in cache[path]:
        return cache[path]['get_dsd']
    msg = get_sdmx_message(path=path, request_params=request_params)
    dsd_object = single_dsd(msg.structure)
    if path not in cache:
        cache[path] = {}
    cache[path]['get_dsd'] = dsd_object
    return dsd_object


def single_dsd(structures):
    if not structures:
        raise ValueError('The SDMX message contains no data structure definition.')
    if len(structures) > 1:
        raise ValueError('The SDMX message contains multiple data structure definitions. '
                         'Please supply a single DSD.')
    return structures[0]


def get_xml_dsd(message):
    """Resolve the DSD's codelist references against a structure message."""
    structure = message if message.tag == 'DataStructure' else single_dsd(message.findall('.//DataStructure'))
    # Codelists are siblings of the DSD, and different agencies and versions
    # can use the same ID. Only include the ones referenced by this DSD.
    lists = message.findall('.//Codelist')
    codelists = {}
    for ref in structure.findall('.//LocalRepresentation/Enumeration/Ref'):
        list_id = ref.get('id')
        if not list_id:
            continue
        for codelist in lists:
            if codelist.get('id') != list_id:
                continue
            if any(codelist.get(key) != ref.get(key)
                   for key in ('agencyID', 'version') if key in ref.attrib):
                continue
            if list_id in codelists and codelists[list_id] is not codelist:
                raise ValueError('Ambiguous SDMX codelist ID: ' + list_id)
            codelists[list_id] = codelist
    return structure, codelists


def parse_xml(path=None, request_params=None):
    if path is None:
        path = get_dsd_url()
    if path in cache and 'parse_xml' in cache[path]:
        return cache[path]['parse_xml']

    xml = files.read_file(path, request_params=request_params)
    it = ET.iterparse(StringIO(xml))
    for _, el in it:
        if '}' in el.tag:
            el.tag = el.tag.split('}', 1)[1]
        # Strip namespaces from attributes too.
        for at in list(el.attrib.keys()):
            if '}' in at:
                newat = at.split('}', 1)[1]
                el.attrib[newat] = el.attrib[at]
                del el.attrib[at]
    if path not in cache:
        cache[path] = {}
    cache[path]['parse_xml'] = it.root
    return it.root


def normalize_indicator_id(indicator_id):
    """Indicator ids sometimes have dashes or dots - standardize around dots."""
    return indicator_id.replace('-', '.')


def __get_series_from_series_code(series, dsd):
    try:
        dimension = next(item for item in dsd.dimensions if item.id == 'SERIES')
        code = next(item for item in dimension.local_representation.enumerated if item.id == series)
        return code
    except:
        return None


def __get_annotation_text(concept, annotation_title):
    matches = []
    try:
        for item in concept.annotations:
            if item.title == annotation_title:
                matches.append(str(item.text))
    except:
        pass
    return matches


def get_indicator_id_from_series_code(series_code, dsd_path=None, request_params=None):
    """Convert a series code to an indicator ID (eg, "1.1.1")."""
    dsd = get_dsd(dsd_path, request_params=request_params)
    series = __get_series_from_series_code(series_code, dsd)
    matches = __get_annotation_text(series, 'Indicator')
    return matches[0] if len(matches) > 0 else None


def get_indicator_code_from_series_code(series_code, dsd_path=None, request_params=None):
    """Convert a series code to an indicator code (eg, "C010101")."""
    dsd = get_dsd(dsd_path, request_params=request_params)
    series = __get_series_from_series_code(series_code, dsd)
    matches = __get_annotation_text(series, 'IndicatorCode')
    return matches[0] if len(matches) > 0 else None


def get_indicator_title_from_series_code(series_code, dsd_path=None, request_params=None):
    """Convert a series code to an indicator title (eg, "Proportion of the...")."""
    dsd = get_dsd(dsd_path, request_params=request_params)
    series = __get_series_from_series_code(series_code, dsd)
    matches = __get_annotation_text(series, 'IndicatorTitle')
    return matches[0] if len(matches) > 0 else None


def __get_series_from_indicator_id(indicator_id, dsd):

    indicator_id = normalize_indicator_id(indicator_id)
    try:
        dimension = next(item for item in dsd.dimensions if item.id == 'SERIES')
        for code in dimension.local_representation.enumerated:
            matches = __get_annotation_text(code, 'Indicator')
            for annotation_text in matches:
                candidate = normalize_indicator_id(annotation_text)
                if candidate == indicator_id:
                    return code
    except:
        return None


def __get_all_series_from_indicator_id(indicator_id, dsd):

    indicator_id = normalize_indicator_id(indicator_id)
    codes = []
    try:
        dimension = next(item for item in dsd.dimensions if item.id == 'SERIES')
        for code in dimension.local_representation.enumerated:
            matches = __get_annotation_text(code, 'Indicator')
            for annotation_text in matches:
                candidate = normalize_indicator_id(annotation_text)
                if candidate == indicator_id:
                    codes.append(code)
    except:
        pass
    return codes


def __get_series_by_annotation_text(annotation_title, annotation_text, dsd):
    try:
        dimension = next(item for item in dsd.dimensions if item.id == 'SERIES')
        for code in dimension.local_representation.enumerated:
            matches = __get_annotation_text(code, annotation_title)
            for candidate in matches:
                if candidate == annotation_text:
                    return code
    except:
        return None


def __get_all_series_by_annotation_text(annotation_title, annotation_text, dsd):
    codes = []
    try:
        dimension = next(item for item in dsd.dimensions if item.id == 'SERIES')
        for code in dimension.local_representation.enumerated:
            matches = __get_annotation_text(code, annotation_title)
            for candidate in matches:
                if candidate == annotation_text:
                    codes.append(code)
    except:
        pass
    return codes


def get_series_code_from_indicator_id(indicator_id, dsd_path=None, request_params=None):
    """Convert an indicator ID (eg, "1.1.1") into a series code."""
    dsd = get_dsd(dsd_path, request_params=request_params)
    series = __get_series_from_indicator_id(indicator_id, dsd)
    try:
        return series.id
    except:
        return None


def get_all_series_codes_from_indicator_id(indicator_id, dsd_path=None, request_params=None):
    """Convert an indicator ID (eg, "1.1.1") into a multiple series codes."""
    dsd = get_dsd(dsd_path, request_params=request_params)
    serieses = __get_all_series_from_indicator_id(indicator_id, dsd)
    try:
        return [series.id for series in serieses]
    except:
        return []


def get_series_code_from_indicator_code(indicator_code, dsd_path=None, request_params=None):
    """Convert an indicator code (eg, "C010101") into a series code."""
    dsd = get_dsd(dsd_path, request_params=request_params)
    series = __get_series_by_annotation_text('IndicatorCode', indicator_code, dsd)
    try:
        return series.id
    except:
        return None


def get_all_series_codes_from_indicator_code(indicator_code, dsd_path=None, request_params=None):
    """Convert an indicator code (eg, "C010101") into a multiple series codes."""
    dsd = get_dsd(dsd_path, request_params=request_params)
    serieses = __get_all_series_by_annotation_text('IndicatorCode', indicator_code, dsd)
    try:
        return [series.id for series in serieses]
    except:
        return []


def get_series_code_from_indicator_title(indicator_title, dsd_path=None, request_params=None):
    """Convert an indicator title (eg, "Proportion of the...") into a series code."""
    dsd = get_dsd(dsd_path, request_params=request_params)
    series = __get_series_by_annotation_text('IndicatorTitle', indicator_title, dsd)
    try:
        return series.id
    except:
        return None


def get_all_series_codes_from_indicator_title(indicator_title, dsd_path=None, request_params=None):
    """Convert an indicator title (eg, "Proportion of the...") into a multiple series codes."""
    dsd = get_dsd(dsd_path, request_params=request_params)
    serieses = __get_all_series_by_annotation_text('IndicatorTitle', indicator_title, dsd)
    try:
        return [series.id for series in serieses]
    except:
        return []


def get_unit_code_from_series_code(series_code, dsd_path=None, request_params=None, fallback='NUMBER'):
    """Perform a best-effort imprecise conversion of a series code into a unit code."""
    dsd = get_dsd(dsd_path, request_params=request_params)
    try:
        series = __get_series_from_series_code(series_code, dsd)
        series_name = str(series.name).lower()
        unit_attribute = next(item for item in dsd.attributes if item.id == 'UNIT_MEASURE')
    except:
        return fallback
    percent_code = None

    for unit in unit_attribute.local_representation.enumerated:
        unit_name = str(unit.name).lower()
        if unit_name == fallback.lower():
            # Skip the fallback in case it appears in other unit names and causes
            # a false match (as "NUMBER" does).
            continue
        if 'percent' in unit_name:
            percent_code = unit.id
        if unit_name in series_name:
            return unit.id

    # Some additional fallbacks.
    if 'proportion' in series_name and percent_code is not None:
        return percent_code

    # Finally a default fallback.
    return fallback
