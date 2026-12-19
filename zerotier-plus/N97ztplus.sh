#!/bin/sh
case ${1-} in
    start_nat|nat-start) exec /koolshare/ztplus/ctl nat;;
esac
