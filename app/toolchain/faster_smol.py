"""faster_smol.py compressAlgo.cpp: the same matches, found once. compresSmol tries many smallest lengths and searches the whole picture again for each; the longest
match at a place doesn't depend on that length, so it is kept. A place that can't beat the longest match so far is skipped after one look. The output stays the same."""
import sys
from pathlib import Path

f = Path(sys.argv[1])
s = f.read_text()


def swap(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)


swap("""    size_t iteration = 0;
    std::vector<char> checkVec(pInput->size());
""", """    static std::vector<unsigned short> known;
    static std::vector<size_t> knownLength, knownOffset;
    if (known != *pInput)
    {
        known = *pInput;
        knownLength.assign(known.size(), (size_t)-1);
        knownOffset.assign(known.size(), 0);
    }
    const unsigned short *in = known.data();
    const size_t size = known.size();
    std::vector<char> checkVec(pInput->size());
""")
a = s.index("        size_t longestLength = 0;\n        size_t longestOffset;\n")
b = s.index("        if (longestLength > 32767)\n", a)
s = s[:a] + """        size_t longestLength = 0;
        size_t longestOffset = 0;
        if (knownLength[startIndex] != (size_t)-1)
        {
            longestLength = knownLength[startIndex];
            longestOffset = knownOffset[startIndex];
        }
        else
        {
            for (size_t searchOffset = 1; searchOffset <= startIndex && searchOffset < 32767; searchOffset++)
            {
                if (startIndex + longestLength >= size)
                    break;
                if (in[startIndex + longestLength] != in[startIndex + longestLength - searchOffset])
                    continue;
                size_t currLength = 0;
                while (startIndex + currLength < size && in[startIndex + currLength] == in[startIndex + currLength - searchOffset])
                    currLength++;
                if (currLength > longestLength)
                {
                    longestLength = currLength;
                    longestOffset = searchOffset;
                }
            }
            knownLength[startIndex] = longestLength;
            knownOffset[startIndex] = longestOffset;
        }

""" + s[b:]
f.write_text(s)
