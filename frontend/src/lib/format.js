export function formatStars(value) {
  const number = Math.round(Number(value) || 0)
  return new Intl.NumberFormat('ru-RU').format(number)
}

export function formatSignedStars(value) {
  const number = Math.round(Number(value) || 0)
  if (number === 0) return '0'
  return `${number > 0 ? '+' : '−'}${formatStars(Math.abs(number))}`
}

export function formatMultiplier(value) {
  const number = Number(value) || 0
  if (number >= 100) return `${number.toFixed(0)}×`
  if (number >= 10) return `${number.toFixed(1)}×`
  return `${number.toFixed(2)}×`
}

export function formatDate(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export const GAME_LABELS = {
  case: 'Кейсы',
  mines: 'Мины',
  crash: 'Краш',
  plinko: 'Плинко',
  slots: 'Слоты',
  upgrade: 'Апгрейд',
  deposit: 'Пополнение',
  referral: 'Реферал',
}

export function gameLabel(game) {
  return GAME_LABELS[game] || game || 'Игра'
}
