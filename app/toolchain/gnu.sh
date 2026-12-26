#!/bin/bash
# gnu.sh WORK OUT: GCC's C compiler and the binutils for ARM, as WebAssembly modules. Needs emcc on the PATH and a normal gcc for the generators.
# WORK holds the unpacked sources: binutils-2.42 and gcc-13.2.0 with gmp-6.2.1, mpfr-4.2.1 and mpc-1.3.1 linked into it as gmp, mpfr, mpc.
set -eu
work=$(realpath "$1"); mkdir -p "$2"; out=$(realpath "$2"); jobs=${JOBS:-$(nproc)}
MODULE="-sMODULARIZE=1 -sEXPORT_NAME=makeTool -sEXPORTED_RUNTIME_METHODS=FS,callMain -sINVOKE_RUN=0 -sEXIT_RUNTIME=1 -sALLOW_MEMORY_GROWTH=1 -sMAXIMUM_MEMORY=2GB -sINITIAL_MEMORY=64MB -sENVIRONMENT=web,worker,node -sFORCE_FILESYSTEM=1"
common="--build=x86_64-linux-gnu --host=wasm32-unknown-emscripten --target=arm-none-eabi --disable-nls --disable-shared --disable-werror"
export ac_cv_func_obstack_vprintf=no
# musl has its own psignal, libiberty would declare another
for s in "$work"/binutils-2.42 "$work"/gcc-13.2.0; do sed -i 's/#ifndef HAVE_PSIGNAL/#if 0/' "$s/libiberty/strsignal.c"; done
tools="CC=emcc CXX=em++ AR=emar RANLIB=emranlib NM=emnm CC_FOR_BUILD=gcc CXX_FOR_BUILD=g++"
mkdir -p "$work/build-binutils" "$work/build-gcc"
relink() { # folder, program, name, stack: link it once more as a module
  mv "$1/$2" "$1/$2.plain"; make -C "$1" "$2" MAKEINFO=true LDFLAGS="$MODULE -sSTACK_SIZE=$4"
  cp "$1/$2" "$out/$3.js"; cp "$1/$2.wasm" "$out/$3.wasm"
}

cd "$work/build-binutils"
[ -f Makefile ] || "$work/binutils-2.42/configure" $common --disable-gdb --disable-gdbserver --disable-sim --disable-gprof --disable-gprofng --disable-plugins --enable-static --without-zstd --without-debuginfod \
  $tools CFLAGS=-O2 CXXFLAGS=-O2 LDFLAGS="-sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=4MB"
make -j$jobs all-gas all-ld all-binutils MAKEINFO=true
relink gas as-new as 4MB
relink ld ld-new ld 4MB
relink binutils objcopy objcopy 4MB
relink binutils objdump objdump 4MB
relink binutils nm-new nm 4MB

cd "$work/build-gcc"
[ -f Makefile ] || "$work/gcc-13.2.0/configure" $common --enable-languages=c --disable-threads --disable-libssp --disable-lto --disable-plugin --disable-libcc1 --disable-bootstrap --disable-multilib --with-newlib \
  --without-headers --without-isl --without-zstd --enable-checking=release --disable-libquadmath --disable-libgomp --disable-gcov --disable-decimal-float \
  $tools CFLAGS=-O2 CXXFLAGS="-O2 -fno-exceptions -fno-rtti" LDFLAGS="-sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=16MB"
make -j$jobs all-gcc
relink gcc cc1 cc1 16MB
