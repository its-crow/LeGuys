-- Le Guys route recorder and checkpoint race prototype.
-- VISE Luau mod for GTA VI build 1.0.2.1.
local BUILD_ID = "0.1.0"
-- Controls: Ctrl+Shift+J records a checkpoint at the current vehicle position.
--           Ctrl+Shift+R starts the recorded checkpoint route.
--           Ctrl+Shift+L clears the recorded route (confirmation required in menu).
-- Race controls are deliberately chorded so they do not consume ManCap keys.
--
-- Route points are stored as independent keys so the route can be edited and
-- recovered without relying on filesystem access from the script sandbox.

local Vehicle = require("vehicle_helpers")
local GameUI = require("game_ui")
local nav_available, WorldNav = pcall(require, "world_nav")
local spawn_hooks_available, SpawnHooks = pcall(require, "spawn_hooks")

local STORE_PREFIX = "leguys.route.v1."
local RACE_PREFIX = "leguys.race.v1."
local CHECKPOINT_RADIUS_M = 24.0
local MAX_CHECKPOINTS = 128
local GPS_ROUTE_SLOT = 6

local route_count = math.floor(tonumber(vise.storage.get(STORE_PREFIX .. "count")) or 0)
route_count = math.max(0, math.min(MAX_CHECKPOINTS, route_count))
local race_state = "READY"
local next_checkpoint = 1
local race_time = 0.0
local last_result = tonumber(vise.storage.get(RACE_PREFIX .. "last_time")) or 0.0
local best_result = tonumber(vise.storage.get(RACE_PREFIX .. "best_time")) or 0.0
local race_name = tostring(vise.storage.get(RACE_PREFIX .. "name") or "Untitled race")
local trigger_mode = tostring(vise.storage.get(RACE_PREFIX .. "trigger") or "manual")
local lap_count = math.max(1, math.min(99, math.floor(tonumber(vise.storage.get(RACE_PREFIX .. "laps")) or 1)))
local completed_laps = 1
local board_prompt = nil
local pending_board_start = false
local status_text = "J: record route point | K: start route"
local show_hud = true
local last_notified_status = ""
local route_markers_dirty = true
local route_blips = {}
local nav_guidance = tostring(vise.storage.get(RACE_PREFIX .. "nav_guidance") or "1") == "1"
local close_traffic = tostring(vise.storage.get(RACE_PREFIX .. "close_traffic") or "1") == "1"
local traffic_filter_token = nil
local pit_stops = {}
local pit_pending = false
local pit_pending_name = ""
local pit_pending_kind = ""
local pit_pending_point = 0

local stop_count = math.floor(tonumber(vise.storage.get(RACE_PREFIX .. "stops.count")) or 0)
stop_count = math.max(0, math.min(128, stop_count))
for i = 1, stop_count do
    local prefix = RACE_PREFIX .. "stop." .. tostring(i) .. "."
    local route_index = math.floor(tonumber(vise.storage.get(prefix .. "route_index")) or 0)
    local stop_name = tostring(vise.storage.get(prefix .. "name") or "Pit stop")
    local stop_kind = tostring(vise.storage.get(prefix .. "kind") or "Service / repair")
    if route_index >= 1 and route_index <= MAX_CHECKPOINTS then
        pit_stops[route_index] = { name = stop_name, kind = stop_kind }
    end
end

local function finite(n: number): boolean
    return n == n and n > -10000000.0 and n < 10000000.0
end

local function parse_point(i: number): (boolean, number, number, number)
    local raw = vise.storage.get(STORE_PREFIX .. tostring(i))
    if type(raw) ~= "string" then
        return false, 0.0, 0.0, 0.0
    end
    local x, y, z = string.match(raw, "^([^,]+),([^,]+),([^,]+)$")
    local nx, ny, nz = tonumber(x), tonumber(y), tonumber(z)
    if nx == nil or ny == nil or nz == nil or not finite(nx) or not finite(ny) or not finite(nz) then
        return false, 0.0, 0.0, 0.0
    end
    return true, nx, ny, nz
end

local function save_point(i: number, x: number, y: number, z: number)
    vise.storage.set(STORE_PREFIX .. tostring(i), string.format("%.3f,%.3f,%.3f", x, y, z))
end

local function clear_route_markers()
    for _, id in ipairs(route_blips) do
        pcall(GameUI.remove_blip, id)
    end
    route_blips = {}
end

local function set_navigation_target(index: number)
    if not nav_guidance or not nav_available or index < 1 or index > route_count then
        return
    end
    local valid, x, y, z = parse_point(index)
    if valid then
        pcall(WorldNav.stop_gps_route, GPS_ROUTE_SLOT)
        local ok = pcall(WorldNav.start_gps_route, GPS_ROUTE_SLOT, x, y, z, {
            color = WorldNav.COLORS.OBJECTIVE,
        })
        if not ok then
            vise.log("LeGuys: GPS route update failed")
        end
    end
end

local function clear_navigation()
    if nav_available then
        pcall(WorldNav.stop_gps_route, GPS_ROUTE_SLOT)
    end
end

local function point_segment_distance_sq(px: number, py: number, ax: number, ay: number, bx: number, by: number): number
    local dx, dy = bx - ax, by - ay
    local length_sq = dx * dx + dy * dy
    if length_sq < 0.001 then
        dx, dy = px - ax, py - ay
        return dx * dx + dy * dy
    end
    local t = math.max(0.0, math.min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    local qx, qy = ax + t * dx, ay + t * dy
    dx, dy = px - qx, py - qy
    return dx * dx + dy * dy
end

local function spawn_is_on_course(req: any): boolean
    if type(req) ~= "table" or not finite(tonumber(req.x) or 10000001.0) or not finite(tonumber(req.y) or 10000001.0) then
        return false
    end
    local px, py = tonumber(req.x), tonumber(req.y)
    for i = 1, route_count - 1 do
        local a_ok, ax, ay = parse_point(i)
        local b_ok, bx, by = parse_point(i + 1)
        if a_ok and b_ok and point_segment_distance_sq(px, py, ax, ay, bx, by) <= 55.0 * 55.0 then
            return true
        end
    end
    return false
end

local function register_traffic_filter()
    if traffic_filter_token ~= nil or not close_traffic or not spawn_hooks_available or not SpawnHooks.available() then
        return
    end
    local ok, token = pcall(SpawnHooks.on_vehicle, function(req)
        if race_state == "RACING" and close_traffic and spawn_is_on_course(req) then
            return "block"
        end
        return nil
    end, 10)
    if ok and type(token) == "number" then
        traffic_filter_token = token
        vise.log("LeGuys: route traffic spawn filter ready (55m course corridor)")
    else
        vise.log("LeGuys: route traffic filter unavailable; normal traffic will continue")
    end
end

local function refresh_route_markers()
    clear_route_markers()
    if route_count == 0 or not vise.native.available() then
        return
    end
    for i = 1, route_count do
        local valid, x, y, z = parse_point(i)
        if valid then
            local label
            if route_count == 1 then
                label = "LE GUYS START / FINISH"
            elseif i == 1 then
                label = "LE GUYS START"
            elseif i == route_count then
                label = "LE GUYS FINISH"
            else
                label = string.format("LE GUYS CHECKPOINT %d", i - 1)
            end
            -- The waypoint-style blip is the supported world-visible route marker.
            local ok, id = pcall(GameUI.blip, {
                coords = { x = x, y = y, z = z },
                text = label,
            })
            if ok and type(id) == "number" then
                table.insert(route_blips, id)
            else
                vise.log(string.format("LeGuys: route marker %d could not be created", i))
            end
        end
    end
end

local function record_checkpoint()
    if race_state ~= "READY" then
        status_text = "Finish or cancel the active race before editing the route."
        vise.log("LeGuys: checkpoint rejected while a race is active")
        return
    end
    local veh = Vehicle.current_vehicle()
    if veh == nil then
        status_text = "Get in the race car to record a checkpoint."
        vise.log("LeGuys: checkpoint rejected because player is not in a vehicle")
        return
    end
    local ok, x, y, z = pcall(vise.native.call, "ENTITY::GET_ENTITY_COORDS", "h,b->v3", veh, true)
    if not ok or not finite(x) or not finite(y) or not finite(z) then
        status_text = "Could not read vehicle position."
        vise.log("LeGuys: checkpoint rejected because vehicle coordinates could not be read")
        return
    end
    if route_count >= MAX_CHECKPOINTS then
        status_text = "Route is full (128 checkpoints)."
        vise.log("LeGuys: checkpoint rejected because route reached 128 points")
        return
    end
    route_count += 1
    save_point(route_count, x, y, z)
    route_markers_dirty = true
    vise.storage.set(STORE_PREFIX .. "count", route_count)
    status_text = string.format("Checkpoint %d recorded. Drive to the next route point and press J.", route_count)
    vise.log(string.format("LeGuys: recorded checkpoint %d at %.1f, %.1f, %.1f", route_count, x, y, z))
end

local function clear_route()
    if race_state ~= "READY" then
        status_text = "Finish or cancel the active race before clearing the route."
        return
    end
    for i = 1, route_count do
        vise.storage.set(STORE_PREFIX .. tostring(i), "")
    end
    route_count = 0
    route_markers_dirty = true
    vise.storage.set(STORE_PREFIX .. "count", 0)
    status_text = "Route cleared."
    vise.log("LeGuys: route cleared")
end

local function remove_board_prompt()
    if board_prompt ~= nil then
        pcall(vise.gameui.prompt_hide, board_prompt)
        board_prompt = nil
    end
end

local function ensure_board_prompt()
    if race_state ~= "READY" or trigger_mode ~= "start_line" or route_count < 2 or board_prompt ~= nil then
        return
    end
    local valid, x, y, z = parse_point(1)
    if not valid then
        return
    end
    local ok, handle = pcall(GameUI.prompt_at, x, y, z + 1.0, "LE GUYS — " .. race_name .. " — START", function()
        pending_board_start = true
    end)
    if ok and handle ~= nil then
        board_prompt = handle
    end
end

local function start_race(from_start_gate: boolean?)
    if race_state ~= "READY" then
        status_text = "A race is already active."
        vise.log("LeGuys: race start rejected because another race is active")
        return
    end
    if route_count < 2 then
        status_text = "Record at least two route points first."
        vise.log("LeGuys: race start rejected because route has fewer than two points")
        return
    end
    for i = 1, route_count do
        local ok = parse_point(i)
        if not ok then
            status_text = string.format("Route checkpoint %d is missing or damaged.", i)
            vise.log(string.format("LeGuys: race start rejected because route point %d is invalid", i))
            return
        end
    end
    race_state = "RACING"
    completed_laps = 1
    next_checkpoint = if from_start_gate then 2 else 1
    race_time = 0.0
    register_traffic_filter()
    set_navigation_target(next_checkpoint)
    remove_board_prompt()
    route_markers_dirty = true
    status_text = string.format("%s started. Drive through the route.", race_name)
    vise.log(string.format("LeGuys: race '%s' started with %d points, laps=%d", race_name, route_count, lap_count))
end

local function cancel_race()
    if race_state == "RACING" then
        race_state = "READY"
        clear_navigation()
        status_text = "Race cancelled."
        vise.log("LeGuys: race cancelled")
    end
end

local function finish_race()
    race_state = "READY"
    clear_navigation()
    last_result = race_time
    if best_result <= 0.0 or race_time < best_result then
        best_result = race_time
        vise.storage.set(RACE_PREFIX .. "best_time", best_result)
    end
    vise.storage.set(RACE_PREFIX .. "last_time", last_result)
    status_text = string.format("%s finished! Time %.2f sec | Best %.2f sec", race_name, last_result, best_result)
    vise.log(string.format("LeGuys: finish time %.3f sec", race_time))
end

local function advance_checkpoint()
    next_checkpoint += 1
    if next_checkpoint > route_count then
        if completed_laps < lap_count then
            completed_laps += 1
            next_checkpoint = 2
            set_navigation_target(next_checkpoint)
            status_text = string.format("Lap %d/%d", completed_laps, lap_count)
        else
            finish_race()
        end
    else
        set_navigation_target(next_checkpoint)
        status_text = string.format("Checkpoint %d/%d", next_checkpoint - 1, math.max(1, route_count - 1))
    end
end

local function distance_sq(ax: number, ay: number, az: number, bx: number, by: number, bz: number): number
    local dx, dy, dz = ax - bx, ay - by, az - bz
    return dx * dx + dy * dy + dz * dz
end

vise.on_tick(function(dt: number)
    GameUI.update()
    if pending_board_start then
        pending_board_start = false
        start_race(true)
    end
    ensure_board_prompt()
    if route_markers_dirty then
        route_markers_dirty = false
        refresh_route_markers()
    end

    local race_modifier = vise.input.is_down("CTRL") and vise.input.is_down("SHIFT")
    if race_modifier and vise.input.just_pressed("J") then
        record_checkpoint()
    end
    if race_modifier and vise.input.just_pressed("R") then
        start_race(false)
    end
    if race_modifier and vise.input.just_pressed("L") then
        clear_route()
    end
    if race_modifier and vise.input.just_pressed("K") then
        cancel_race()
    end

    -- Use the game's own toast so confirmations remain visible when VISE's
    -- custom DX12 overlay is bypassed for frame-generation compatibility.
    if status_text ~= last_notified_status then
        last_notified_status = status_text
        local ok, notice_id = pcall(vise.gameui.notice, "toast", "LE GUYS", status_text, nil, 3)
        if not ok or type(notice_id) ~= "number" then
            pcall(vise.native.call, "VISE::_SHOW_SUBTITLE", "buf,i32->u32", status_text, 3000)
        end
    end

    if race_state ~= "RACING" then
        return
    end

    if pit_pending then
        status_text = string.format("PIT STOP — %s (%s) — press E when service is complete", pit_pending_name, pit_pending_kind)
        if vise.input.just_pressed("E") then
            pit_pending = false
            status_text = "Pit stop complete. Rejoining the race."
            vise.log(string.format("LeGuys: pit stop complete at point %d", pit_pending_point))
            advance_checkpoint()
        end
        return
    end

    local veh = Vehicle.current_vehicle()
    if veh == nil then
        status_text = "Race paused: enter a vehicle or press Ctrl+Shift+K to cancel."
        return
    end

    race_time += math.max(0.0, math.min(dt, 0.25))
    local ok, x, y, z = pcall(vise.native.call, "ENTITY::GET_ENTITY_COORDS", "h,b->v3", veh, true)
    if not ok then
        status_text = "Race paused: position unavailable."
        return
    end

    local valid, cx, cy, cz = parse_point(next_checkpoint)
    if not valid then
        status_text = "Route data error. Press Ctrl+Shift+K to cancel."
        return
    end

    if distance_sq(x, y, z, cx, cy, cz) <= CHECKPOINT_RADIUS_M * CHECKPOINT_RADIUS_M then
        local stop = pit_stops[next_checkpoint]
        if stop ~= nil then
            pit_pending = true
            pit_pending_name = stop.name
            pit_pending_kind = stop.kind
            pit_pending_point = next_checkpoint
            status_text = string.format("PIT STOP — %s (%s) — press E when service is complete", pit_pending_name, pit_pending_kind)
            vise.log(string.format("LeGuys: entered pit stop '%s' (%s) at point %d", pit_pending_name, pit_pending_kind, pit_pending_point))
        else
            advance_checkpoint()
        end
    end
end)

vise.ui.on_hud(function()
    if not show_hud then
        return
    end
    local label = status_text
    if race_state == "RACING" then
        label = string.format("%s  |  LAP %d/%d  |  CP %d/%d  |  %.2f s", race_name, completed_laps, lap_count, math.max(1, next_checkpoint - 1), math.max(1, route_count - 1), race_time)
    end
    vise.ui.draw_rect(22, 28, 470, 58, 0.04, 0.06, 0.10, 0.82, 6.0)
    vise.ui.draw_text(36, 37, "LE GUYS  •  ROUTE PROTOTYPE", 0.25, 0.90, 0.72, 1.0)
    vise.ui.draw_text(36, 58, label, 0.95, 0.97, 1.0, 1.0)
end)

vise.ui.on_menu(function()
    vise.ui.window("Le Guys — Race Control", function()
        vise.ui.text("Route points: " .. tostring(route_count) .. " / " .. tostring(MAX_CHECKPOINTS))
        vise.ui.text("Last: " .. string.format("%.2f sec", last_result) .. "  |  Best: " .. string.format("%.2f sec", best_result))
        vise.ui.separator()
        if vise.ui.button("Record checkpoint (Ctrl+Shift+J)") then
            record_checkpoint()
        end
        if vise.ui.button("Start checkpoint race (Ctrl+Shift+R)") then
            start_race()
        end
        if vise.ui.button("Cancel race (Ctrl+Shift+K)") then
            cancel_race()
        end
        if vise.ui.button("Clear route (Ctrl+Shift+L)") then
            clear_route()
        end
        local next_show, changed = vise.ui.checkbox("Show race HUD", show_hud)
        if changed then
            show_hud = next_show
        end
        vise.ui.text(status_text)
    end, { x = 36, y = 100, w = 430, h = 190 })
end)

vise.on_unload(function()
    clear_route_markers()
    GameUI.close_all()
    remove_board_prompt()
    if race_state == "RACING" then
        vise.log("LeGuys: script unloaded during race; runtime state discarded")
    end
end)

if not nav_available then
    vise.log("LeGuys: optional world_nav module unavailable; GPS route guidance may be limited")
end
if not spawn_hooks_available then
    vise.log("LeGuys: optional spawn_hooks module unavailable; traffic spawn filtering is unavailable")
end
vise.log(string.format(
    "LeGuys: loaded name='%s' route_points=%d trigger=%s laps=%d nav_guidance=%s close_traffic=%s",
    race_name,
    route_count,
    trigger_mode,
    lap_count,
    tostring(nav_guidance),
    tostring(close_traffic)
))
