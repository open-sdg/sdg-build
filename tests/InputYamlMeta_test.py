import sdg
import os
import inputs_common
import pytest
import yaml

def test_yaml_meta_input():

    meta_pattern = os.path.join('tests', 'assets', 'meta', 'yaml', '*.yml')
    meta_input = sdg.inputs.InputYamlMeta(
        path_pattern=meta_pattern,
        git=False,
    )
    indicator_options = sdg.IndicatorOptions()
    meta_input.execute(indicator_options=indicator_options)

    inputs_common.assert_input_has_correct_meta(meta_input.indicators['1-1-1'].meta)

def test_yaml_meta_input_with_problems():
    meta_pattern = os.path.join('tests', 'assets', 'meta', 'yaml-with-problems', '*.yml')
    meta_input = sdg.inputs.InputYamlMeta(
        path_pattern=meta_pattern,
        git=False,
    )
    indicator_options = sdg.IndicatorOptions()
    with pytest.raises(Exception) as e_info:
        meta_input.execute(indicator_options=indicator_options)


def test_duplicate_metadata_keys(tmp_path):
    path = tmp_path / '1-1-1.yml'
    path.write_text("indicator_name: First\n'indicator_name': Second\n")
    source = sdg.inputs.InputYamlMeta(path_pattern=str(path), git=False)

    with pytest.raises(yaml.constructor.ConstructorError, match="duplicate metadata key 'indicator_name'") as error:
        source.execute(indicator_options=sdg.IndicatorOptions())
    assert error.value.problem_mark.name == str(path)
    assert error.value.context_mark.line == 0
    assert error.value.problem_mark.line == 1


def test_nested_duplicate_in_remote_metadata(monkeypatch):
    source = sdg.inputs.InputYamlMetaRemote(indicator_id_map={'metadata.yml': '1-1-1'})
    content = "es:\n  title: First\n  title: Second\n"
    monkeypatch.setattr(source, 'fetch_file', lambda url: content)

    with pytest.raises(yaml.constructor.ConstructorError, match="duplicate metadata key 'title'"):
        source.execute(indicator_options=sdg.IndicatorOptions())


def test_metadata_can_override_merged_keys(tmp_path):
    path = tmp_path / '1-1-1.yml'
    path.write_text("en: &base\n  title: Name\nes:\n  <<: *base\n  title: Nombre\n")
    meta = sdg.inputs.InputYamlMeta(git=False).read_meta_at_path(path)

    assert meta['en']['title'] == 'Name'
    assert meta['es']['title'] == 'Nombre'
