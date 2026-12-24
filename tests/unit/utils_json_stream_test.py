from docker.utils.json_stream import (
    json_splitter,
    json_stream,
    split_buffer,
    stream_as_text,
)


class TestJsonSplitter:

    def test_json_splitter_no_object(self):
        data = '{"foo": "bar'
        assert json_splitter(data) is None

    def test_json_splitter_with_object(self):
        data = '{"foo": "bar"}\n  \n{"next": "obj"}'
        assert json_splitter(data) == ({'foo': 'bar'}, '{"next": "obj"}')

    def test_json_splitter_leading_whitespace(self):
        data = '\n   \r{"foo": "bar"}\n\n   {"next": "obj"}'
        assert json_splitter(data) == ({'foo': 'bar'}, '{"next": "obj"}')


class TestStreamAsText:

    def test_stream_with_non_utf_unicode_character(self):
        stream = [b'\xed\xf3\xf3']
        output = ''.join(stream_as_text(stream))
        assert output == '���'

    def test_stream_with_utf_character(self):
        stream = ['ěĝ'.encode()]
        output, = stream_as_text(stream)
        assert output == 'ěĝ'


class TestJsonStream:

    def test_with_falsy_entries(self):
        stream = [
            '{"one": "two"}\n{}\n',
            "[1, 2, 3]\n[]\n",
        ]
        output = list(json_stream(stream))
        assert output == [
            {'one': 'two'},
            {},
            [1, 2, 3],
            [],
        ]

    def test_with_leading_whitespace(self):
        stream = [
            '\n  \r\n  {"one": "two"}{"x": 1}',
            '  {"three": "four"}\t\t{"x": 2}'
        ]
        output = list(json_stream(stream))
        assert output == [
            {'one': 'two'},
            {'x': 1},
            {'three': 'four'},
            {'x': 2}
        ]

    def test_chunk_boundaries(self):
        data = '{"stream": "h\u00e9llo \u65e5\u672c"}\r\n{"a": 1}\r\n'.encode()
        expected = [{'stream': 'h\u00e9llo \u65e5\u672c'}, {'a': 1}]
        for i in range(1, len(data)):
            assert list(json_stream([data[:i], data[i:]])) == expected

    def test_truncated_character(self):
        assert ''.join(stream_as_text([b'a\xc3'])) == 'a\ufffd'

    def test_text_after_truncated_character(self):
        assert ''.join(stream_as_text([b'\xe2', 'ok'])) == '\ufffdok'
        assert list(json_stream([b'{"a": "\xe2', 'ok"}'])) == [
            {'a': '\ufffdok'}
        ]


class TestSplitBuffer:

    def test_trailing_whitespace_is_kept(self):
        assert list(split_buffer([b'abc\n  '])) == ['abc\n', '  ']
