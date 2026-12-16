package io.nekohasekai.sfa.bg;

import android.os.ParcelFileDescriptor;

interface IAutoRedirectHandler {
    ParcelFileDescriptor getJudgeFlow();
    oneway void writeLog(int level, String message);
    ParcelFileDescriptor getRedirectListener();
    ParcelFileDescriptor getRouteAddressSet();
}
