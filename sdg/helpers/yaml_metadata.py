"""YAML loaders for indicator metadata."""

import yaml


class _UniqueMetadataKeys:
    def compose_mapping_node(self, anchor):
        node = super().compose_mapping_node(anchor)
        # Check each mapping before merge keys are expanded. A field may
        # explicitly override a default inherited through <<.
        first_marks = {}
        for key_node, _ in node.value:
            if not isinstance(key_node, yaml.ScalarNode):
                continue
            if key_node.tag in ('tag:yaml.org,2002:merge', 'tag:yaml.org,2002:value'):
                continue
            key = self.construct_object(key_node)
            if key in first_marks:
                raise yaml.constructor.ConstructorError(
                    'first occurrence of metadata key', first_marks[key],
                    f'duplicate metadata key {key!r}', key_node.start_mark,
                )
            first_marks[key] = key_node.start_mark
        return node


class MetadataLoader(_UniqueMetadataKeys, yaml.FullLoader):
    """Load local metadata with the usual FullLoader types."""


class SafeMetadataLoader(_UniqueMetadataKeys, yaml.SafeLoader):
    """Load remote metadata with the usual SafeLoader types."""
