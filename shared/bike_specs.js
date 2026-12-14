/* web-bike-toolkit Shared Constants & Cross-Module State Helpers */
(function (global) {
    'use strict';

    const WBT_WHEEL_PRESETS = [
        { key: '700C', value: '2105', label: '700×25C（公路車常見 / 2105mm）', dia: 26.46 },
        { key: '700_23', value: '2096', label: '700×23C（2096mm）', dia: 26.28 },
        { key: '700_28', value: '2136', label: '700×28C（2136mm）', dia: 26.78 },
        { key: '650B', value: '2148', label: '650B / 27.5"×2.1（2148mm）', dia: 26.93 },
        { key: '26_195', value: '2050', label: '26"×1.95（2050mm）', dia: 25.70 },
        { key: '26', value: '2070', label: '26" 559（傘兵/大折 50-559 / 2070mm）', dia: 25.94 },
        { key: '24_520', value: '1755', label: '24" 520（MR4跑車 25-520 / 1755mm）', dia: 22.44 },
        { key: '20_451', value: '1545', label: '20" 451（Verge/跑格 28-451 / 1545mm）', dia: 19.96 },
        { key: '20_451_wide', value: '1565', label: '20"×1-1/4（ISO451 / 1565mm）', dia: 19.62 },
        { key: '20_406', value: '1490', label: '20" 406（大行/Tern標準 40-406 / 1490mm）', dia: 19.13 },
        { key: '20_406_bmx', value: '1515', label: '20"×1.75（ISO406 / 1515mm）', dia: 18.99 },
        { key: '18', value: '1345', label: '18" 355（鳥車/IVE 37-355 / 1345mm）', dia: 16.89 },
        { key: '16_349', value: '1300', label: '16" 349（小布/Mint 35-349 / 1300mm）', dia: 16.50 },
        { key: '16_305', value: '1190', label: '16" 305（小16 F-16 37-305 / 1190mm）', dia: 14.92 },
        { key: '14', value: '1020', label: '14" 極小徑（K3/Freedom 35-254 / 1020mm）', dia: 12.80 },
        { key: '8', value: '645', label: '8" 微型（CarryMe 32-137 / 645mm）', dia: 8.07 },
        { key: 'custom', value: 'custom', label: '自訂（手動輸入周長 mm）', dia: null }
    ];

    const WBT_INTERNAL_HUBS = {
        none: { name: '無內變速 (1.00)', ratios: [1.0] },
        bwr: { name: 'Brompton BWR 3速 (0.64 / 1.00 / 1.57)', ratios: [0.64, 1.00, 1.57] },
        sturmey3: { name: 'Sturmey Archer 3速 (0.75 / 1.00 / 1.333)', ratios: [0.75, 1.00, 1.333] },
        alfine8: { name: 'Shimano Alfine 8速 (0.527~1.615)', ratios: [0.527, 0.644, 0.748, 0.851, 1.00, 1.223, 1.419, 1.615] },
        alfine11: { name: 'Shimano Alfine 11速 (0.527~2.153)', ratios: [0.527, 0.681, 0.770, 0.878, 0.995, 1.134, 1.292, 1.462, 1.667, 1.888, 2.153] },
        rohloff: { name: 'Rohloff Speedhub 14速 (0.279~1.467)', ratios: [0.279, 0.316, 0.360, 0.409, 0.464, 0.528, 0.600, 0.682, 0.774, 0.881, 1.00, 1.135, 1.292, 1.467] }
    };

    function readJson(key) {
        try {
            const raw = localStorage.getItem(key);
            return raw ? JSON.parse(raw) : null;
        } catch (e) {
            return null;
        }
    }

    function writeJson(key, val) {
        try {
            localStorage.setItem(key, JSON.stringify(val));
            return true;
        } catch (e) {
            return false;
        }
    }

    function getQueryParams() {
        const params = new URLSearchParams(window.location.search || '');
        const obj = {};
        params.forEach((v, k) => { obj[k] = v; });
        return obj;
    }

    global.WBT = {
        WHEEL_PRESETS: WBT_WHEEL_PRESETS,
        INTERNAL_HUBS: WBT_INTERNAL_HUBS,
        readJson: readJson,
        writeJson: writeJson,
        getQueryParams: getQueryParams
    };
})(window);
