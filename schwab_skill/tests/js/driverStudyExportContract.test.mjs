import test from "node:test";
import assert from "node:assert/strict";
import { pinStudyExportPath, fullStudyMatchesSummary } from "../../webapp/static/modules/driverStudyExportContract.js";

const row = {ticker:"CVX",driver_id:"XLE",n:5,sample_start:"2025-01-02",sample_end:"2025-01-09",coefficient:.87,ci_low:.8,ci_high:.9,partial_r2:.71,holdout:{error_reduction:0,rmse_lagged_driver:1.2,rmse_baseline:1.2,n_test:2}};
const summary={as_of:"2025-01-09",frequency:"daily",exposures:[{...row,rolling_full_count:2,rolling:[{end:"2025-01-09"}]}]};
const raw={as_of:"2025-01-09",frequency:"daily",status:"ok",exposures:[{...row,rolling:[{end:"2025-01-08"},{end:"2025-01-09"}]}]};
test("export pins cutoff and exact full view",()=>{
 assert.equal(pinStudyExportPath("/api/research-desk/driver-studies?frequency=daily&view=summary",summary),"/api/research-desk/driver-studies?frequency=daily&view=full&as_of=2025-01-09");
 assert.equal(pinStudyExportPath("/api/a?view=full",{}),"");
});
test("raw export matches exact displayed metrics and window count",()=>{
 assert.equal(fullStudyMatchesSummary(summary,raw,"sensitivity"),true);
 assert.equal(fullStudyMatchesSummary(summary,{...raw,as_of:"2025-01-10"},"sensitivity"),false);
 assert.equal(fullStudyMatchesSummary(summary,{...raw,exposures:[{...raw.exposures[0],coefficient:.99}]},"sensitivity"),false);
 assert.equal(fullStudyMatchesSummary(summary,{...raw,exposures:[{...row,rolling:[{}]}]},"sensitivity"),false);
 assert.equal(fullStudyMatchesSummary(summary,{...raw,delivery:{view:"summary"}},"sensitivity"),false);
});
test("industry export checks exact cutoff, metrics and equity series",()=>{
 const data={as_of:"2025-01-09",industry:{result:{summary:{n_months:2,ending_equity_net:1.01,cagr_net:.06,max_drawdown_net:.1},series:[{date:"2024-11-30",value:1.02},{date:"2024-12-31",value:1.01}]}}};
 const altered=structuredClone(data);altered.industry.result.series[0].value=1.1;
 assert.equal(fullStudyMatchesSummary(data,structuredClone(data),"industry"),true);
 assert.equal(fullStudyMatchesSummary(data,altered,"industry"),false);
});
