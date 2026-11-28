-- Headless boot test for the FRLG-mode build. Mashes buttons to get through the intro,
-- then reports the engine state. ADDR is generated from the linker map by the workflow.
local out = io.open(os.getenv("QL_OUT") or "ql-smoke.txt", "w")
local function log(s) out:write(s .. "\n"); out:flush() end
local frame, reached, walkFrom = 0, nil, nil
local MAX = 30000
local K = C.GBA_KEY
callbacks:add("frame", function()
  frame = frame + 1
  local cb2 = emu:read32(ADDR.gMain + 4)
  local ql = emu:read8(ADDR.gQuestLogState)
  if not reached then
    emu:clearKeys(0x3FF)
    local phase = frame % 40
    if phase < 4 then emu:addKey(K.A) elseif phase == 20 then emu:addKey(K.START) end
    if cb2 == ADDR.CB2_Overworld + 1 then reached = frame; walkFrom = frame + 60; log("overworld at frame " .. frame) end
  elseif frame > walkFrom and frame < walkFrom + 600 then
    emu:clearKeys(0x3FF)
    emu:addKey(((frame - walkFrom) // 40) % 2 == 0 and K.DOWN or K.UP)
  end
  if frame % 600 == 0 then log(string.format("frame %d cb2=%08X questLogState=%d", frame, cb2, ql)) end
  if reached and frame == walkFrom + 700 then
    log(string.format("RESULT overworld=yes questLogState=%d", ql)); out:close(); os.exit(0)
  end
  if frame >= MAX then log(string.format("RESULT overworld=%s questLogState=%d cb2=%08X", tostring(reached ~= nil), ql, cb2)); out:close(); os.exit(reached and 0 or 1) end
end)
