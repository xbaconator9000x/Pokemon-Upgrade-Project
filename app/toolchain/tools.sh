#!/bin/bash
# tools.sh ENGINE OUT: the engine's own small programs (gbagfx, preproc, mapjson ...) as WebAssembly modules. Needs emcc on the PATH.
set -e
engine=$(realpath "$1"); mkdir -p "$2"; out=$(realpath "$2")
MODULE="-sMODULARIZE=1 -sEXPORT_NAME=makeTool -sEXPORTED_RUNTIME_METHODS=FS,callMain -sINVOKE_RUN=0 -sEXIT_RUNTIME=1 -sALLOW_MEMORY_GROWTH=1 -sMAXIMUM_MEMORY=1GB -sINITIAL_MEMORY=16MB -sSTACK_SIZE=2MB -sENVIRONMENT=web,worker,node -sFORCE_FILESYSTEM=1"
cd "$engine/tools"
c() { local name=$1 dir=$2; shift 2; echo "$name"; (cd "$dir" && emcc -O2 -w $MODULE -o "$out/$name.js" "$@"); }
cpp() { local name=$1 dir=$2; shift 2; echo "$name"; (cd "$dir" && em++ -O2 -w -fexceptions $MODULE -o "$out/$name.js" "$@"); }
c gbagfx gbagfx -std=c11 -DPNG_SKIP_SETJMP_CHECK -sUSE_LIBPNG=1 -sUSE_ZLIB=1 main.c convert_png.c gfx.c jasc_pal.c lz.c rl.c util.c font.c huff.c
c trainerproc trainerproc main.c
c gbafix gbafix gbafix.c
cpp preproc preproc -std=c++11 asm_file.cpp c_file.cpp charmap.cpp io.cpp preproc.cpp string_parser.cpp utf8.cpp
cpp scaninc scaninc -std=c++11 asm_file.cpp c_file.cpp scaninc.cpp source_file.cpp
cpp mid2agb mid2agb -std=c++11 agb.cpp error.cpp main.cpp midi.cpp tables.cpp
cpp wav2agb wav2agb -std=c++17 converter.cpp wav2agb.cpp wav_file.cpp
cpp compresSmol compresSmol -std=c++17 compresSmol.cpp compressAlgo.cpp tANS.cpp
cpp compresSmolTilemap compresSmol -std=c++17 mainTiles.cpp compressSmolTiles.cpp tANS.cpp compressAlgo.cpp
cpp jsonproc jsonproc -std=c++17 -I . jsonproc.cpp
cpp mapjson mapjson -std=c++17 json11.cpp mapjson.cpp
