// Every text the page shows, in each language it speaks.
//
// An entry is a string, in which {name} is filled in by t() of app.js, or a
// function of the values, where the wording depends on them (plurals, optional
// parts). To add a language, copy one block, translate it, and add its code to
// LANGUAGES in config.py.
(function () {
  'use strict';

  var num = function (n) { return Number(n).toLocaleString('en-US'); };
  // plural(1, 'visitor') = '1 visitor', plural(3, 'visitor') = '3 visitors'
  var plural = function (n, one, many) { return num(n) + ' ' + (Number(n) === 1 ? one : (many || one + 's')); };
  var two = function (n) { return ('0' + n).slice(-2); };

  var en = {
    'lang.other': '中文',
    'lang.switch': 'Switch language',
    'title': 'Site visitors',
    'sub.source': 'data from Google Analytics',
    'loading': 'Loading…',
    'noData': 'No data for this period',
    'unknown': 'Unknown',
    'unknownCity': 'Unknown city',
    'unknownPlace': 'Unknown place',
    'comma': ', ',
    'listSep': ', ',
    'colon': ': ',
    'paren': ' ({text})',
    'expandAll': 'Expand all',
    'collapseAll': 'Collapse all',
    'dur': function (v) {
      var s = Math.round(v.s);
      if (s < 60) return s + ' s';
      if (s < 3600) return Math.floor(s / 60) + ' min ' + two(s % 60) + ' s';
      return Math.floor(s / 3600) + ' h ' + two(Math.floor(s % 3600 / 60)) + ' min';
    },
    'weekdays': ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'],
    'device.desktop': 'Desktop', 'device.mobile': 'Phone', 'device.tablet': 'Tablet', 'device.smart tv': 'TV',

    // counted things
    'n.visitors': function (v) { return plural(v.n, 'visitor'); },
    'n.views': function (v) { return plural(v.n, 'view'); },
    'n.sessions': function (v) { return plural(v.n, 'session'); },
    'n.started': function (v) { return plural(v.n, 'session') + ' started here'; },
    'n.scrolls': function (v) { return plural(v.n, 'time', 'times') + ' read to the bottom'; },
    'n.times': function (v) { return plural(v.n, 'click'); },
    'n.ghViews': function (v) { return plural(v.n, 'view'); },
    'n.clones': function (v) { return plural(v.n, 'clone'); },
    'n.people': function (v) { return plural(v.n, 'person', 'people'); },
    'n.sClicks': function (v) { return plural(v.n, 'click'); },
    'n.impressions': function (v) { return plural(v.n, 'impression'); },
    'count.total': '{n} in total',
    'count.people': function (v) { return plural(v.n, 'visitor'); },

    // header
    'ranges.label': 'Time range',
    'range.today': 'Today', 'range.7d': '7 days', 'range.30d': '30 days', 'range.90d': '90 days', 'range.all': 'All',
    'range.allSince': 'All (since {month})',
    'day.prev': 'Previous day', 'day.pick': 'A single day', 'day.next': 'Next day',
    'tabs.label': 'Pages',
    'tab.overview': 'Overview',
    'tab.visitors': 'Visitors',
    'stamp': 'local data pulled at {when} ({zone} time)',
    'stamp.pulling': ' · pulling newer data…',
    'stamp.error': 'Pulling newer data failed; this is the local data of {when}: {error}',
    'err.login': 'log in first',
    'err.load': 'Could not load: {message}',
    'err.visitors': 'Could not load the visitors: {message}',
    'err.search': 'Could not load the Google Search data: {message}',
    'err.realtime': 'No realtime data: {message}',

    // series titles: "Visitors per day", "Clicks per hour on 12-05"
    'per.day': 'per day', 'per.month': 'per month', 'per.hourToday': 'per hour today', 'per.hourOf': 'per hour on {day}',
    'title.visitors': 'Visitors {per}',
    'title.views': 'Views {per}',
    'title.ghViews': 'Views {per}',
    'title.ghClones': 'Clones {per}',
    'title.sClicks': 'Clicks {per}',
    'title.sImpressions': 'Impressions {per}',

    // realtime
    'live.h': 'Realtime',
    'live.users': 'Visitors in the last 30 minutes',
    'live.perMinute': 'Visitors per minute',
    'live.country': 'Country or region',
    'live.pages': 'Pages being viewed',
    'live.thisMinute': 'this minute',
    'live.minutesAgo': '{n} min ago',
    'live.30ago': '30 min ago',
    'live.now': 'now',
    'live.nobody': 'Nobody right now',
    'live.events': function (v) { return plural(v.views, 'view') + ' · ' + plural(v.clicks, 'outbound click'); },
    'live.note': function (v) {
      return 'Read at ' + v.at + '; the server reads the realtime report of Google Analytics every ' + plural(v.minutes, 'minute') +
        (v.left === null ? '' : '; ' + v.left + '% of today\'s realtime quota is left') + '.';
    },
    'live.noteError': 'The latest reading failed; the numbers above were read at {at}: {error}',

    // visitors over time
    'vis.h': 'Visitors',
    'tile.today': 'Today', 'tile.7': 'Last 7 days', 'tile.30': 'Last 30 days', 'tile.range': 'Selected range',
    'vis.caption': 'A visitor is a distinct browser; a view is one page opened, so one person reading three pages counts three views. Today\'s numbers take a few hours to be complete.',

    // engagement
    'eng.h': 'Engagement',
    'eng.rate': 'Engagement rate', 'eng.rate.note': 'share of engaged sessions',
    'eng.session': 'Average session', 'eng.session.note': 'per session',
    'eng.pages': 'Pages per session', 'eng.pages.note': 'pages opened in a session',
    'eng.returning': 'Returning visitors',
    'eng.new': 'New visitors {n}',
    'eng.caption': 'A session is one browser\'s continuous stretch of browsing; it ends after 30 minutes without activity. An engaged session lasted more than 10 seconds or had 2 or more page views. A returning visitor is a browser that had been here before this period; a browser that came for the first time in this period and then again counts on both sides.',

    // places
    'geo.h': 'Where from',
    'geo.countryCity': 'Country or region / City',
    'geo.language': 'Language',
    'geo.caption': 'On the map, the closer a colour is to the right end of the legend, the more visitors; grey places had none, and a dot is a place too small to draw as a shape (Singapore, Malta). On the map, visitors from Taiwan, Hong Kong and Macao are counted with China. The list below ranks countries and regions by visitors, named as Google Analytics names them; click one to unfold its cities. Places are Google\'s estimate from the IP address, and cities are imprecise: a city such as Council Bluffs hosts data centres, so its visits are mostly programs, not people. Language is the language of the visitor\'s browser, ranked by visitors.',
    'places.cities': function (v) { return '· ' + plural(v.n, 'city', 'cities'); },
    'places.expand': function (v) { return ' · click to unfold ' + plural(v.n, 'city', 'cities'); },
    'places.collapse': function (v) { return ' · click to fold ' + plural(v.n, 'city', 'cities'); },
    'places.cityTip': '{city}, {country} · {visitors}',
    'map.one': '1 visitor',
    'map.max': '{n}',
    'map.none': 'no visitors',
    'map.missing': '· Not on the map: {list}',

    // pages
    'pages.h': 'Pages',
    'pages.views': 'Views',
    'pages.time': 'Time per visitor',
    'pages.scrolls': 'Read to the bottom',
    'pages.caption.a': 'Views: the number in brackets is visitors. ',
    'pages.caption.b': 'Time per visitor: the total time the page was in the foreground ÷ its visitors, for the 15 pages with the most visitors; in brackets, visitors. Read to the bottom: counted once per view that scrolls past 90% of the page; in brackets, its share of the page\'s views.',
    'pages.timeTip': '{label} · {dur} per visitor · {visitors}',
    'pages.scrollShare': ' · {share} of {views} views',
    'pages.noScrolls': 'Nobody read to the bottom in this period',

    // sources
    'src.h': 'Sources',
    'src.sources': 'Source',
    'src.landing': 'Landing page',
    'src.caption': 'Both ranked by sessions. Source: where visitors clicked from; "Direct" covers a typed address, a bookmark, and links opened from apps such as mail or chat. Landing page: the first page of a session; "Unknown" is a session whose first page Google did not record.',
    'source.direct': 'Direct', 'source.search': 'search', 'source.link': 'link',

    // Google Search
    'search.h': 'Google Search',
    's.clicks': 'Clicks', 's.clicks.note': 'from a search result to this site',
    's.impressions': 'Impressions', 's.impressions.note': 'this site shown in search results',
    's.ctr': 'CTR', 's.ctr.note': 'clicks ÷ impressions',
    's.position': 'Average position', 's.position.note': '1 = the first search result',
    's.queries': 'Queries',
    's.pages': 'Pages',
    's.queryCount': 'top {shown} of {total}',
    's.none': 'Google has no data for this period',
    's.added': ' (the site was added to Search Console on {day})',
    's.note': function (v) {
      return 'From Google Search Console; Google Search only. An impression is one appearance of a page of this site in someone\'s results; ' +
        'the average position is the mean rank at which it appeared, lower is better. Ranked by clicks, then by impressions. ' +
        'Google leaves out queries that are too rare, so the query rows add up to less than the totals above. ' +
        (v.first ? 'In this period Google has data from ' + v.first + ' to ' + v.last + '; ' : '') +
        'Google cuts days in Pacific time, the last two days or so are not out yet, and it keeps 16 months.';
    },

    // outbound clicks
    'out.h': 'Outbound clicks',
    'out.count': '{n} in total',
    'out.note': 'How often visitors clicked a link that leaves the site. Clicks from {day} on carry the link\'s text; earlier ones have the address only, and only on pages that had the tag then. A click of today takes a few hours to appear here; "Realtime" above counts it at once.',
    'out.empty': 'No outbound clicks in this period',
    'out.page': 'On page', 'out.link': 'Link clicked', 'out.clicks': 'Clicks',
    'out.first': 'Show the first {n}',
    'out.all': 'Show all {n}',

    // GitHub
    'gh.h': 'GitHub repositories',
    'gh.views': 'Views', 'gh.clones': 'Clones', 'gh.referrers': 'Referrers',
    'gh.referrers.note': 'GitHub\'s last 14 days, whatever the range',
    'gh.count': function (v) { return plural(v.views, 'view') + ' · ' + plural(v.clones, 'clone'); },
    'gh.uniques': ' · daily unique people added up: {n}',
    'gh.empty': 'Nothing recorded in this period',
    'gh.noReferrers': 'Nothing in GitHub\'s last 14 days',
    'gh.note': function (v) {
      return 'A view is someone opening a page of the repository on github.com; a clone is a person or a program downloading the whole repository. ' +
        'Only the public repositories of ' + v.owner + ' are counted; the number after a name is its stars. In brackets: the distinct people of each day, added up, so someone who comes on two days counts twice. ' +
        'GitHub keeps only the last 14 days; this page has read and kept them every 6 hours since ' + (v.first || 'today') + ', and nothing earlier can be had. ' +
        'GitHub cuts days in UTC, a few hours off the ' + v.zone + ' days used above. Referrers: the site a visitor clicked from to reach a repository; in brackets, people.';
    },

    // devices
    'dev.h': 'Devices',
    'dev.browsers': 'Browsers',
    'dev.systems': 'Operating systems',
    'dev.caption': 'All ranked by visitors.',

    // visitors seen by the realtime report
    'livev.h': 'Seen by the realtime report',
    'livev.caption': 'Google Analytics\' standard reports run several hours behind, so these visits are not in the list below yet; this is what the realtime report saw of them. It gives only country, city, device and the page\'s title, no browser, no page address and no link address; visits of one day from one city count as one visitor. The server reads the realtime report on a timer, and an entry leaves this block once the standard report has caught up and the list below shows it.',
    'livev.online': 'Online, but no page view recorded in this time',
    'livev.view': 'Opened “{title}”',
    'livev.scroll': 'Read to the bottom',

    // visitors one by one
    'vlist.h': 'Visitors one by one',
    'vlist.search': 'Search city, country, page, source, link, device',
    'vlist.searchLabel': 'Search visitors',
    'vlist.filters': 'Filters',
    'vlist.sort': 'Sort',
    'sort.recent': 'Most recent first', 'sort.stay': 'Longest stay first', 'sort.steps': 'Most steps first',
    'flag.back': 'Returning', 'flag.new': 'First visit', 'flag.click': 'Clicked a link out', 'flag.pages': '2+ pages', 'flag.stay': 'Stayed 30 s+',
    'vlist.count': function (v) {
      return (v.matching === null ? '' : num(v.matching) + ' matching / ') + plural(v.total, 'visitor') +
        (v.total > v.shown ? ', the latest ' + num(v.shown) + ' listed' : '') +
        (v.pages > 1 ? ' · page ' + v.page + ' / ' + v.pages : '');
    },
    'vlist.onlyPerson': 'Only this visitor: {label}',
    'vlist.clear': '× Clear',
    'vlist.noMatch': 'No visitor matches the filters',
    'vlist.none': 'No visitors in this period',
    'vlist.noDetail': 'No detail for this period: Google Analytics keeps it for the last two months only',
    'vlist.day': function (v) { return v.day + ' ' + v.weekday + ' · ' + plural(v.n, 'visitor'); },
    'vlist.note': function (v) {
      return 'A visitor is everything on one day that shares country, city, browser, operating system and screen resolution, rebuilt from the by-the-minute data of Google Analytics; GA itself does not report single visitors. ' +
        'Two people who share all five are counted as one, and one person who changes city as two' +
        (v.hasDetail ? '; for this period GA\'s own visitor count' + (v.manyDays ? ' (each day\'s, added up)' : '') + ' is ' + num(v.ga) + ', and this list has ' + num(v.total) + '. ' : '. ') +
        'Times are ' + v.zone + ' time, to the minute; within a minute the order is page views, scrolls, clicks, which need not be the real order. ' +
        'Unfolding a visitor shows: place (down to the region), device and system version, language, the date of the first visit and its source, how many days they came, the time spent on each page, and where each page was opened from. ' +
        '"First visit" is the date GA first saw the browser; how "came on N days" is counted is explained under "Regulars" below; time spent counts only while the page is in the foreground. ' +
        'GA keeps the by-the-minute data for the last two months only; a copy of each day is kept here and stays' +
        (v.hasDetail && v.manyDays ? '; the earliest day with detail in this period is ' + v.first : '') + '.';
    },
    'fact.place': 'Place', 'fact.device': 'Device', 'fact.language': 'Language', 'fact.first': 'First visit', 'fact.came': 'Came', 'fact.stay': 'Stayed',
    'fact.thisDay': 'this day',
    'fact.firstSource': ', first source: {source}',
    'fact.cameText': function (v) { return 'on ' + plural(v.days, 'day') + ' with detail, ' + plural(v.sessions, 'session'); },
    'fact.last': function (v) { return '; last time ' + v.day + ' (' + plural(v.ago, 'day') + ' earlier)'; },
    'fact.dates': '; days: {list}',
    'fact.stayTotal': '{dur} in all',
    'ref.thisSite': 'this site {path}',
    'session.source': 'Source: {source}',
    'session.noViews': 'No page view recorded',
    'step.view': 'Opened {page}',
    'step.from': 'from {from}',
    'step.scroll': 'Read to the bottom of {page}',
    'step.click': 'Clicked',
    'mark.days': 'came on {n} days',
    'mark.returning': 'returning',
    'mark.links': 'links ×{n}',
    'pager.prev': 'Previous page', 'pager.next': 'Next page',

    // regulars
    'reg.h': 'Regulars',
    'reg.count': function (v) { return plural(v.n, 'visitor') + ' came on 2 or more days' + (v.n > v.shown ? ', top ' + v.shown + ' listed' : ''); },
    'reg.days': function (v) { return plural(v.n, 'day'); },
    'reg.sessions': function (v) { return '(' + plural(v.n, 'session') + ')'; },
    'reg.tip': function (v) {
      return v.place + ' · first seen ' + v.first + ' · on ' + plural(v.days, 'day') + ' with detail, ' + plural(v.sessions, 'session') + ', ' + v.from + ' to ' + v.to;
    },
    'reg.firstSeen': ' (first seen {day})',
    'reg.note': 'Click a row to list every visit of that person. The same person = the same country, city, browser, operating system and screen resolution, and the same date of first visit as recorded by Google Analytics. ' +
      'Days and sessions are counted over the days kept here in detail (since {since}), whatever range is selected; the date of first visit is GA\'s and can be earlier. ' +
      'Someone who clears cookies, switches browser or moves to another city is taken for a new person. In brackets: sessions, each one continuous stretch of browsing.'
  };

  var zh = {
    'lang.other': 'EN',
    'lang.switch': '切换语言',
    'title': '网站访问统计',
    'sub.source': '数据来自 Google Analytics',
    'loading': '读取中…',
    'noData': '这段时间没有数据',
    'unknown': '未知',
    'unknownCity': '未知城市',
    'unknownPlace': '未知地点',
    'comma': '，',
    'listSep': '、',
    'colon': '：',
    'paren': '（{text}）',
    'expandAll': '全部展开',
    'collapseAll': '全部收起',
    'dur': function (v) {
      var s = Math.round(v.s);
      if (s < 60) return s + ' 秒';
      if (s < 3600) return Math.floor(s / 60) + ' 分 ' + two(s % 60) + ' 秒';
      return Math.floor(s / 3600) + ' 小时 ' + two(Math.floor(s % 3600 / 60)) + ' 分';
    },
    'weekdays': ['周日', '周一', '周二', '周三', '周四', '周五', '周六'],
    'device.desktop': '电脑', 'device.mobile': '手机', 'device.tablet': '平板', 'device.smart tv': '电视',

    'n.visitors': function (v) { return num(v.n) + ' 位访客'; },
    'n.views': function (v) { return num(v.n) + ' 次浏览'; },
    'n.sessions': function (v) { return num(v.n) + ' 次访问'; },
    'n.started': function (v) { return num(v.n) + ' 次访问从这里开始'; },
    'n.scrolls': function (v) { return num(v.n) + ' 次滑到底部'; },
    'n.times': function (v) { return num(v.n) + ' 次'; },
    'n.ghViews': function (v) { return num(v.n) + ' 次访问'; },
    'n.clones': function (v) { return num(v.n) + ' 次 clone'; },
    'n.people': function (v) { return num(v.n) + ' 人'; },
    'n.sClicks': function (v) { return num(v.n) + ' 次点击'; },
    'n.impressions': function (v) { return num(v.n) + ' 次 impression'; },
    'count.total': '共 {n} 个',
    'count.people': '共 {n} 位',

    'ranges.label': '时间范围',
    'range.today': '今天', 'range.7d': '7 天', 'range.30d': '30 天', 'range.90d': '90 天', 'range.all': '全部',
    'range.allSince': '全部（{month} 起）',
    'day.prev': '前一天', 'day.pick': '某一天', 'day.next': '后一天',
    'tabs.label': '页面',
    'tab.overview': '总览',
    'tab.visitors': '访客明细',
    'stamp': '本地数据拉取于 {when}（{zone} 时间）',
    'stamp.pulling': ' · 正在拉取新数据…',
    'stamp.error': '拉取新数据失败，显示的是本地 {when} 的数据：{error}',
    'err.login': '需要先登录',
    'err.load': '读取失败：{message}',
    'err.visitors': '读取访客明细失败：{message}',
    'err.search': '读取 Google 搜索数据失败：{message}',
    'err.realtime': '实时数据读不到：{message}',

    'per.day': '每天', 'per.month': '每月', 'per.hourToday': '今天每小时', 'per.hourOf': '{day} 每小时',
    'title.visitors': '{per}的访客数',
    'title.views': '{per}的浏览次数',
    'title.ghViews': '{per}的访问次数',
    'title.ghClones': '{per}的 clone 次数',
    'title.sClicks': '{per}的点击次数',
    'title.sImpressions': '{per}的 impressions',

    'live.h': '实时',
    'live.users': '过去 30 分钟的访客',
    'live.perMinute': '每分钟的访客',
    'live.country': '所在国家或地区',
    'live.pages': '正在看的页面',
    'live.thisMinute': '这一分钟',
    'live.minutesAgo': '{n} 分钟前',
    'live.30ago': '30 分钟前',
    'live.now': '现在',
    'live.nobody': '现在没有人在看',
    'live.events': function (v) { return num(v.views) + ' 次浏览 · ' + num(v.clicks) + ' 次外链点击'; },
    'live.note': function (v) {
      return '读取于 ' + v.at + '，服务每 ' + v.minutes + ' 分钟读一次 Google Analytics 的实时报表' +
        (v.left === null ? '' : '；今天的实时额度还剩 ' + v.left + '%') + '。';
    },
    'live.noteError': '最近一次读取失败，上面是 {at} 读到的：{error}',

    'vis.h': '访客数',
    'tile.today': '今天', 'tile.7': '过去 7 天', 'tile.30': '过去 30 天', 'tile.range': '所选范围',
    'vis.caption': '访客 = 不同的浏览器；浏览次数 = 打开页面的次数，同一个人看三页算三次。今天的数字要过几个小时才完整。',

    'eng.h': '参与度',
    'eng.rate': 'Engagement rate', 'eng.rate.note': '有参与的访问所占比例',
    'eng.session': '平均访问时长', 'eng.session.note': '每次访问',
    'eng.pages': '每次访问页数', 'eng.pages.note': '每次访问打开的页面数',
    'eng.returning': '回访访客',
    'eng.new': '新访客 {n}',
    'eng.caption': '一次访问 = 同一个浏览器连续的一段浏览，停 30 分钟没有动作就算结束。有参与的访问 = 停留超过 10 秒，或者看了 2 页以上。回访访客 = 这段时间之前就来过的浏览器；同一个浏览器在这段时间里第一次来、之后又来，会两边各算一次。',

    'geo.h': '地区',
    'geo.countryCity': '国家或地区 / City',
    'geo.language': 'Language',
    'geo.caption': '地图上颜色越接近图例右端访客越多，灰色是没有访客的地方，圆点是面积太小画不出形状的地方（如 Singapore、Malta）。地图上台湾、香港、澳门的访客算在中国里。下面的排行按访客数排，名称是 Google Analytics 给的，点一行展开它下面的 city。地区由 Google 根据 IP 推算，city 一级有误差；Council Bluffs 这类城市是数据中心所在地，多半是程序在访问，不是人。Language 是访客浏览器设置的语言，按访客数排。',
    'places.cities': '· {n} 个 city',
    'places.expand': ' · 点击展开 {n} 个 city',
    'places.collapse': ' · 点击收起 {n} 个 city',
    'places.cityTip': '{city}，{country} · {visitors}',
    'map.one': '1 位访客',
    'map.max': '{n} 位',
    'map.none': '没有访客',
    'map.missing': '· 不在地图上：{list}',

    'pages.h': '页面',
    'pages.views': '浏览次数',
    'pages.time': '人均停留时间',
    'pages.scrolls': '滑到底部的次数',
    'pages.caption.a': '浏览次数：括号里是访客数；',
    'pages.caption.b': '人均停留时间：页面在前台显示的总时长 ÷ 访客数，只列访客最多的 15 个页面，括号里是访客数。滑到底部：一次浏览滑过页面高度的 90% 记一次，括号里是它占该页浏览次数的比例。',
    'pages.timeTip': '{label} · 人均 {dur} · {visitors}',
    'pages.scrollShare': ' · 占 {views} 次浏览的 {share}',
    'pages.noScrolls': '这段时间没有人滑到底部',

    'src.h': '来源',
    'src.sources': '来源',
    'src.landing': '着陆页',
    'src.caption': '都按访问次数排。来源：访客是从哪里点进来的，「直接访问」包括输入网址、书签，以及从微信、邮件等 App 里打开。着陆页：一次访问打开的第一个页面；「未知」是 Google 没有记到第一个页面的访问。',
    'source.direct': '直接访问', 'source.search': '搜索', 'source.link': '链接',

    'search.h': 'Google 搜索',
    's.clicks': '点击', 's.clicks.note': '从搜索结果点进本站',
    's.impressions': 'Impressions', 's.impressions.note': '本站出现在搜索结果里',
    's.ctr': 'CTR', 's.ctr.note': '点击 ÷ impressions',
    's.position': '平均排名', 's.position.note': '1 = 搜索结果第一位',
    's.queries': '搜索词',
    's.pages': '页面',
    's.queryCount': '前 {shown} 个，共 {total} 个',
    's.none': 'Google 在这段时间没有数据',
    's.added': '（本站 {day} 才加进 Search Console）',
    's.note': function (v) {
      return '数据来自 Google Search Console，只算 Google 搜索。Impression = 有人搜索时本站的某个页面出现在结果里一次；' +
        '平均排名 = 出现时排在第几位的平均，越小越靠前。按点击次数排，点击相同按 impressions 排。' +
        '太少见的搜索词 Google 不列出，所以搜索词各行加起来小于上面的总数。' +
        (v.first ? '这段时间里 Google 有数据的日子是 ' + v.first + ' 到 ' + v.last + '；' : '') +
        'Google 按太平洋时间分天，最近两天左右的数据还没出来，最多保留 16 个月。';
    },

    'out.h': '外链点击',
    'out.count': '共 {n} 次',
    'out.note': '访客点击跳出本站的链接的次数。{day} 起的点击带有按钮文字；更早的记录只有地址，而且只覆盖当时装了统计的页面。当天的点击要过几个小时才出现在这里，上面「实时」里能先看到次数。',
    'out.empty': '这段时间没有外链点击',
    'out.page': '所在页面', 'out.link': '点击的链接', 'out.clicks': '次数',
    'out.first': '只看前 {n} 条',
    'out.all': '显示全部 {n} 条',

    'gh.h': 'GitHub 仓库',
    'gh.views': '访问次数', 'gh.clones': 'Clone 次数', 'gh.referrers': '来源',
    'gh.referrers.note': 'GitHub 的过去 14 天，不跟所选范围变',
    'gh.count': function (v) { return '共 ' + num(v.views) + ' 次访问 · ' + num(v.clones) + ' 次 clone'; },
    'gh.uniques': ' · 每天的人数相加 {n}',
    'gh.empty': '这段时间没有记录',
    'gh.noReferrers': 'GitHub 的过去 14 天里没有记录',
    'gh.note': function (v) {
      return '访问 = 有人在 github.com 上打开仓库的页面；clone = 有人或程序把仓库的代码整个下载了一份。' +
        '只算 ' + v.owner + ' 名下公开的仓库，仓库名后面是 star 数。括号里是每天的不同人数相加，同一个人隔天再来算两次。' +
        'GitHub 只保留最近 14 天，这里从 ' + (v.first || '今天') + ' 起每 6 小时读一次并存下来，更早的拿不到。' +
        'GitHub 按 UTC 分天，和上面按 ' + v.zone + ' 时间分天差几个小时。来源 = 访客是从哪个网站点进仓库的，括号里是人数。';
    },

    'dev.h': '设备',
    'dev.browsers': '浏览器',
    'dev.systems': '系统',
    'dev.caption': '都按访客数排。',

    'livev.h': '实时看到的访客',
    'livev.caption': 'Google Analytics 的正式报表要晚几个小时，这些访问还没进到下面的明细里，先用实时报表看到的内容顶上。实时报表只给 country、city、设备和页面标题，没有浏览器、页面地址和外链地址；同一天同一个 city 的访问算一位。服务定时读取实时报表，正式报表追上之后这里的条目会消失，改由下面的明细显示。',
    'livev.online': '在线，但这段时间没有记到打开页面',
    'livev.view': '打开「{title}」',
    'livev.scroll': '滑到底部',

    'vlist.h': '访客明细',
    'vlist.search': '搜索 city、country、页面、来源、外链、设备',
    'vlist.searchLabel': '搜索访客',
    'vlist.filters': '筛选',
    'vlist.sort': '排序',
    'sort.recent': '最近的在前', 'sort.stay': '停留最久在前', 'sort.steps': '步骤最多在前',
    'flag.back': '回访', 'flag.new': '第一次来', 'flag.click': '点了外链', 'flag.pages': '看了 2 页以上', 'flag.stay': '停留 30 秒以上',
    'vlist.count': function (v) {
      return (v.matching === null ? '' : '符合 ' + num(v.matching) + ' 位 / ') + '共 ' + num(v.total) + ' 位' +
        (v.total > v.shown ? '，只列最近 ' + num(v.shown) + ' 位' : '') +
        (v.pages > 1 ? ' · 第 ' + v.page + ' / ' + v.pages + ' 页' : '');
    },
    'vlist.onlyPerson': '只看这位访客：{label}',
    'vlist.clear': '× 取消',
    'vlist.noMatch': '没有符合筛选条件的访客',
    'vlist.none': '这段时间没有访客',
    'vlist.noDetail': '这段时间没有明细：Google Analytics 只保留最近两个月的',
    'vlist.day': '{day} {weekday} · {n} 位',
    'vlist.note': function (v) {
      return '一位访客 = 同一天里 country、city、浏览器、系统、屏幕分辨率都相同的访问，是从 Google Analytics 的分钟级数据里还原的，不是 GA 直接给的。' +
        '这五项都相同的两个人会被算成一位，同一个人换了城市会被算成两位' +
        (v.hasDetail ? '；这段时间 GA 自己记的访客数' + (v.manyDays ? '（每天相加）' : '') + '是 ' + num(v.ga) + '，这里分出 ' + num(v.total) + ' 位。' : '。') +
        '时间是 ' + v.zone + ' 时间，只精确到分钟；同一分钟里按打开、滑到底部、点击的顺序排，不一定是真实的先后。' +
        '展开一位访客能看到：地点（到省 / 州）、设备和系统版本、语言、第一次来的日期和那次的来源、来过几天、每一页的停留时间，以及每次打开页面是从哪里过来的。' +
        '「第一次来」= GA 第一次见到这个浏览器的日期；「来过 N 天」的算法见下面「常客」的说明；停留时间只算页面在前台显示的时间。' +
        'GA 只保留最近两个月的分钟级数据，这里每天存一份到本地，存下来的不会丢' + (v.hasDetail && v.manyDays ? '；这段时间里最早有明细的是 ' + v.first : '') + '。';
    },
    'fact.place': '地点', 'fact.device': '设备', 'fact.language': '语言', 'fact.first': '第一次来', 'fact.came': '来过', 'fact.stay': '停留',
    'fact.thisDay': '就是这一天',
    'fact.firstSource': '，那次的来源：{source}',
    'fact.cameText': '有明细的日子里来过 {days} 天、{sessions} 次访问',
    'fact.last': '；上一次 {day}（{ago} 天前）',
    'fact.dates': '；哪几天：{list}',
    'fact.stayTotal': '共 {dur}',
    'ref.thisSite': '本站 {path}',
    'session.source': '来源：{source}',
    'session.noViews': '没有记到打开页面',
    'step.view': '打开 {page}',
    'step.from': '从 {from} 过来',
    'step.scroll': '滑到底部 {page}',
    'step.click': '点击外链',
    'mark.days': '来过 {n} 天',
    'mark.returning': '回访',
    'mark.links': '外链 ×{n}',
    'pager.prev': '上一页', 'pager.next': '下一页',

    'reg.h': '常客',
    'reg.count': function (v) { return '来过 2 天以上的共 ' + v.n + ' 位' + (v.n > v.shown ? '，列前 ' + v.shown + ' 位' : ''); },
    'reg.days': '{n} 天',
    'reg.sessions': '({n} 次访问)',
    'reg.tip': '{place} · 首次 {first} · 有明细的日子里来过 {days} 天、{sessions} 次访问，{from} 到 {to}',
    'reg.firstSeen': '（首次 {day}）',
    'reg.note': '点一行可以只看这个人的全部访问。同一个人 = country、city、浏览器、系统、屏幕分辨率都相同，并且 Google Analytics 记的首次到访日期也相同。' +
      '天数和访问次数只统计本地有明细的日子（{since} 起），不跟所选范围变；首次到访日期是 GA 记的，可以早于这一天。' +
      '清了 cookie、换了浏览器或换了城市的人会被当成新的人。括号里是访问次数，一次访问 = 连续的一段浏览。'
  };

  window.SITESTATS_TEXT = { en: en, zh: zh };
})();
