import { computed } from 'vue'

export function useDigitalTwinRoutes(store) {
/* -------------------------
   ROUTES & TAGS
--------------------------*/
function get_route_tags(route_name) {
  let tags = []

  for (let i = 0; i < store.routes.length; i++) {
    if (route_name === store.routes[i].route) {
      tags = store.routes[i].tags
      break
    }
  }

  return tags
}

function get_suffix_depot_route_tags(car_id) {
  let tags = []
  
  for (let i = 0; i < store.car_depot_routes.length; i++) {
    if (car_id === store.car_depot_routes[i].auto_id) {
      tags = store.car_depot_routes[i].tags_suffix
      break
    }
  }

  return tags
}

function get_prefix_depot_route_tags(car_id) {
  let tags = []
  
  for (let i = 0; i < store.car_depot_routes.length; i++) {
    if (car_id === store.car_depot_routes[i].auto_id) {
      tags = store.car_depot_routes[i].tags_prefix
      break
    }
  }

  return tags
}

const tagMap = computed(() => {
  const map = {}
  for (const t of store.tag_positions) {
    map[t.tag_id] = {
      x: t.tag_pos.x,
      y: t.tag_pos.y
    }
  }
  return map
})

function getRouteTags(car_id, route_name) {
  if (route_name === 'inactive') return []
  let route_tags = get_route_tags(route_name)
  let depot_prefix_tags = get_prefix_depot_route_tags(car_id)
  let depot_suffix_tags = get_suffix_depot_route_tags(car_id)
  let tags = [...depot_suffix_tags, ...route_tags, ...depot_prefix_tags]
  
  return tags
}

/* Code to generate route lines */
const generatePath = ((car_id, route_name) => {
  if (route_name === 'inactive') return ''
  let route_tags = get_route_tags(route_name)
  let depot_prefix_tags = get_prefix_depot_route_tags(car_id)
  let depot_suffix_tags = get_suffix_depot_route_tags(car_id)
  let tags = [...depot_suffix_tags, ...route_tags, ...depot_prefix_tags]
  let positions = []

   // Collect and scale all tag positions
  for (let i = 0; i < tags.length; i++) {
    for (let j = 0; j < store.tag_positions.length; j++) {
        if (tags[i] === store.tag_positions[j].tag_id) {
          positions.push({
            x: store.tag_positions[j].tag_pos.x * store.factor_x,
            y: store.tag_positions[j].tag_pos.y * store.factor_y
          })
          break;
        }
      }
  }

  if (positions.length === 0) return ''
  if (positions.length === 1) return `M ${positions[0].x.toFixed(2)} ${positions[0].y.toFixed(2)}`

  // Remove consecutive duplicate points before calculating corner tangents.
  positions = positions.filter((point, index) => index === 0 ||
    point.x !== positions[index - 1].x || point.y !== positions[index - 1].y)

  const format = point => `${point.x.toFixed(2)} ${point.y.toFixed(2)}`
  let path = `M ${format(positions[0])}`
  const cornerFraction = 0.25

  for (let i = 1; i < positions.length - 1; i++) {
    const previous = positions[i - 1]
    const point = positions[i]
    const next = positions[i + 1]
    const incoming = { x: point.x - previous.x, y: point.y - previous.y }
    const outgoing = { x: next.x - point.x, y: next.y - point.y }
    const inLength = Math.hypot(incoming.x, incoming.y)
    const outLength = Math.hypot(outgoing.x, outgoing.y)
    const cross = (incoming.x * outgoing.y - incoming.y * outgoing.x) / (inLength * outLength)

    // Keep straight sections and reversals unchanged.
    if (Math.abs(cross) < 0.001) {
      path += ` L ${format(point)}`
      continue
    }

    // Limit rounding to a quarter of the shorter adjacent segment.
    const distance = Math.min(inLength, outLength) * cornerFraction
    const entry = {
      x: point.x - incoming.x / inLength * distance,
      y: point.y - incoming.y / inLength * distance
    }
    const exit = {
      x: point.x + outgoing.x / outLength * distance,
      y: point.y + outgoing.y / outLength * distance
    }
    path += ` L ${format(entry)} Q ${format(point)} ${format(exit)}`
  }

  if (positions.length > 1) path += ` L ${format(positions[positions.length - 1])}`
  return positions.length > 1 ? path + 'Z' : path;
})


  return { tagMap, getRouteTags, generatePath }
}
