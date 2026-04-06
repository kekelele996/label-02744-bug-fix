/**
 * LRC 播放器核心逻辑
 * 功能：播放控制、歌词同步、批量下载
 * 版本：1.0
 */

(function () {
  'use strict';

  // ========== API 配置 ==========
  // 开发环境使用 localhost:5000，生产环境使用相对路径
  var isDev = location.hostname === 'localhost' && location.port !== '3000';
  var API = isDev ? 'http://localhost:5000/api' : '/api';

  // ========== DOM 元素引用 ==========
  var trackListEl = document.getElementById('track-list');
  var lyricPlaceholder = document.getElementById('lyric-placeholder');
  var lyricLinesEl = document.getElementById('lyric-lines');
  var audio = document.getElementById('audio');
  var coverImg = document.getElementById('cover-img');
  var coverPlaceholder = document.getElementById('cover-placeholder');
  var bgBlur = document.getElementById('bg-blur');
  var nowPlayingNameEl = document.getElementById('now-playing-name');
  var nowPlayingMetaEl = document.getElementById('now-playing-meta');
  var timeCurrent = document.getElementById('time-current');
  var timeTotal = document.getElementById('time-total');
  var progress = document.getElementById('progress');
  var volume = document.getElementById('volume');
  var btnPlay = document.getElementById('btn-play');
  var btnPrev = document.getElementById('btn-prev');
  var btnNext = document.getElementById('btn-next');
  var btnShuffle = document.getElementById('btn-shuffle');
  var btnRepeat = document.getElementById('btn-repeat');
  var btnLike = document.getElementById('btn-like');
  var btnRefresh = document.getElementById('btn-refresh');
  var btnBatchDownload = document.getElementById('btn-batch-download');
  var modalOverlay = document.getElementById('modal-overlay');
  var modalList = document.getElementById('modal-list');
  var modalClose = document.getElementById('modal-close');
  var modalCancel = document.getElementById('modal-cancel');
  var modalConfirm = document.getElementById('modal-confirm');
  var toastEl = document.getElementById('toast');

  // ========== 播放器状态 ==========
  var tracks = [];           // 歌曲列表
  var currentIndex = -1;     // 当前播放索引
  var lyricLines = [];       // 当前歌词数据
  var shuffleMode = false;   // 随机播放模式
  var repeatMode = false;    // 单曲循环模式
  var toastTimer = null;     // Toast 定时器

  // ========== 工具函数 ==========
  
  /**
   * 显示 Toast 提示
   * @param {string} msg - 提示消息
   */
  function showToast(msg) {
    if (toastTimer) clearTimeout(toastTimer);
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    toastTimer = setTimeout(function () { 
      toastEl.classList.remove('show'); 
      toastTimer = null; 
    }, 2500);
  }

  /**
   * HTML 转义，防止 XSS
   * @param {string} s - 原始字符串
   * @returns {string} 转义后的字符串
   */
  function escapeHtml(s) { 
    var d = document.createElement('div'); 
    d.textContent = s; 
    return d.innerHTML; 
  }

  /**
   * 属性值转义
   * @param {string} s - 原始字符串
   * @returns {string} 转义后的字符串
   */
  function escapeAttr(s) { 
    return escapeHtml(s).replace(/"/g, '&quot;'); 
  }

  /**
   * 解码属性值
   * @param {string} s - 编码后的字符串
   * @returns {string} 解码后的字符串
   */
  function decodeAttr(s) { 
    var d = document.createElement('div'); 
    d.innerHTML = s.replace(/&quot;/g, '"'); 
    return d.textContent; 
  }

  /**
   * 格式化时间为 m:ss 格式
   * @param {number} s - 秒数
   * @returns {string} 格式化后的时间
   */
  function formatTime(s) { 
    var m = Math.floor(s / 60), 
        sec = Math.floor(s % 60); 
    return m + ':' + (sec < 10 ? '0' : '') + sec; 
  }

  // ========== 歌曲列表管理 ==========
  
  /**
   * 设置歌曲列表
   * @param {Array} list - 歌曲列表数据
   */
  function setTracks(list) {
    tracks = list || [];
    currentIndex = tracks.length > 0 ? 0 : -1;
    renderTrackList();
    
    var emptyView = document.getElementById('right-empty-view');
    var playerArea = document.getElementById('right-player-area');
    
    if (tracks.length === 0) {
      trackListEl.innerHTML = '<li class="text-white/30 py-3 text-left text-xs">暂无曲目</li>';
      if (emptyView) emptyView.classList.remove('hidden');
      if (playerArea) playerArea.classList.add('hidden');
    } else {
      if (emptyView) emptyView.classList.add('hidden');
      if (playerArea) playerArea.classList.remove('hidden');
    }
  }

  /**
   * 渲染歌曲列表
   */
  function renderTrackList() {
    trackListEl.innerHTML = tracks.map(function (t, i) {
      var activeClass = i === currentIndex ? 'text-white' : 'text-white/50 hover:text-white/70';
      return '<li class="track-item flex items-center gap-2 py-2 rounded cursor-pointer ' + activeClass + '" data-index="' + i + '">' +
        '<input type="checkbox" class="batch-check flex-shrink-0" data-id="' + (t.id || '') + '" data-name="' + escapeAttr(t.name || '') + '" />' +
        '<span class="flex-1 truncate text-sm">' + escapeHtml(t.name || '') + '</span>' +
        (t.hasLrc ? '<span class="lrc-tag">LRC</span>' : '') +
        '</li>';
    }).join('');
    
    // 绑定点击事件
    trackListEl.querySelectorAll('[data-index]').forEach(function (el) {
      el.addEventListener('click', function (e) {
        if (e.target.type === 'checkbox') return;
        currentIndex = parseInt(el.dataset.index, 10);
        renderTrackList();
        loadAndPlay(tracks[currentIndex]);
      });
    });
    
    // 阻止复选框点击冒泡
    trackListEl.querySelectorAll('.batch-check').forEach(function (cb) { 
      cb.addEventListener('click', function (e) { e.stopPropagation(); }); 
    });
  }

  // ========== 播放控制 ==========
  
  /**
   * 加载并播放歌曲
   * @param {Object} track - 歌曲数据
   * @param {boolean} autoPlay - 是否自动播放，默认 true
   */
  function loadAndPlay(track, autoPlay) {
    if (!track) return;
    if (autoPlay === undefined) autoPlay = true;
    
    // 更新播放信息显示
    nowPlayingNameEl.textContent = track.name || '—';
    nowPlayingNameEl.setAttribute('title', track.name || '');
    nowPlayingMetaEl.textContent = track.name || '—';
    
    // 重置封面
    coverImg.classList.add('hidden');
    coverPlaceholder.classList.remove('hidden');
    
    // 加载封面
    var coverUrl = API + '/cover/' + encodeURIComponent(track.filename);
    coverImg.onerror = function () { 
      coverImg.classList.add('hidden'); 
      coverPlaceholder.classList.remove('hidden'); 
      bgBlur.style.backgroundImage = ''; 
    };
    coverImg.onload = function () {
      coverImg.classList.remove('hidden');
      coverPlaceholder.classList.add('hidden');
      bgBlur.style.backgroundImage = 'url(' + coverImg.src + ')';
    };
    coverImg.src = coverUrl;
    
    // 重置歌词
    lyricPlaceholder.classList.remove('hidden');
    lyricLinesEl.innerHTML = '';
    lyricLines = [];
    
    // 加载音频
    audio.src = API + '/audio/' + encodeURIComponent(track.filename);
    audio.load();
    
    // 加载歌词
    fetch(API + '/lyric/' + encodeURIComponent(track.filename))
      .then(function (r) { return r.json(); })
      .then(function (data) {
        lyricLines = data.lines || [];
        lyricLinesEl.innerHTML = lyricLines.length ? lyricLines.map(function (line, i) {
          return '<p class="lyric-line" data-time="' + line.time + '" data-index="' + i + '">' + escapeHtml(line.text) + '</p>';
        }).join('') : '';
        
        if (lyricLines.length > 0) {
          lyricPlaceholder.classList.add('hidden');
        } else { 
          lyricPlaceholder.textContent = data.message || '暂无歌词'; 
          lyricPlaceholder.classList.remove('hidden'); 
        }
        
        if (autoPlay) { 
          btnPlay.textContent = '❚❚'; 
          audio.play().catch(function () {}); 
        } else { 
          btnPlay.textContent = '▶'; 
        }
      })
      .catch(function () { 
        lyricLines = []; 
        lyricPlaceholder.textContent = '暂无歌词'; 
        lyricPlaceholder.classList.remove('hidden'); 
        if (!autoPlay) btnPlay.textContent = '▶'; 
      });
    
    if (autoPlay) { 
      btnPlay.textContent = '❚❚'; 
      audio.play().catch(function () {}); 
    }
  }

  /**
   * 更新播放时间和歌词同步
   */
  function updateTime() {
    var cur = audio.currentTime, 
        dur = audio.duration;
    if (!isFinite(dur)) return;
    
    // 更新时间显示
    timeCurrent.textContent = formatTime(cur);
    timeTotal.textContent = formatTime(dur);
    
    // 更新进度条
    progress.value = (cur / dur) * 100;
    progress.style.setProperty('--progress', progress.value + '%');
    
    // 查找当前高亮歌词行
    var activeIndex = -1;
    for (var i = lyricLines.length - 1; i >= 0; i--) { 
      if (lyricLines[i].time <= cur) { 
        activeIndex = i; 
        break; 
      } 
    }
    
    // 歌词滚动同步
    var lyricScroll = document.getElementById('lyric-scroll');
    var scrollContainer = lyricScroll;
    var containerHeight = scrollContainer.clientHeight;
    var centerY = containerHeight / 2;
    
    lyricLinesEl.querySelectorAll('.lyric-line').forEach(function (el, i) {
      el.classList.toggle('active', i === activeIndex);
      if (i === activeIndex) {
        // 计算滚动位置，使高亮行居中
        if (el.offsetTop + el.offsetHeight / 2 > centerY) {
          var targetScroll = el.offsetTop - centerY + el.offsetHeight / 2;
          scrollContainer.scrollTo({ top: targetScroll, behavior: 'smooth' });
        }
      }
    });
  }

  /**
   * 播放下一首
   */
  function playNext() {
    if (tracks.length === 0) return;
    
    if (shuffleMode) {
      currentIndex = Math.floor(Math.random() * tracks.length);
    } else if (currentIndex < tracks.length - 1) {
      currentIndex++;
    } else {
      currentIndex = 0;
    }
    
    renderTrackList(); 
    loadAndPlay(tracks[currentIndex]);
  }

  /**
   * 播放上一首
   */
  function playPrev() {
    if (tracks.length === 0) return;
    currentIndex = currentIndex <= 0 ? tracks.length - 1 : currentIndex - 1;
    renderTrackList(); 
    loadAndPlay(tracks[currentIndex]);
  }

  // ========== 批量下载模态框 ==========
  
  var downloadState = {
    isDownloading: false,
    total: 0,
    completed: 0,
    saveToLocal: true
  };
  
  /**
   * 更新下载进度显示
   */
  function updateDownloadProgress(current, total, status) {
    var progressEl = document.getElementById('download-progress');
    var statusEl = document.getElementById('download-status');
    var progressBarEl = document.getElementById('download-progress-bar');
    
    if (progressEl && total > 0) {
      var percent = Math.round((current / total) * 100);
      progressEl.textContent = current + ' / ' + total;
      if (progressBarEl) {
        progressBarEl.style.width = percent + '%';
      }
    }
    if (statusEl && status) {
      statusEl.textContent = status;
    }
  }
  
  /**
   * 触发浏览器下载文件
   * @param {string|Blob} content - 文件内容（字符串或 Blob）
   * @param {string} filename - 文件名
   */
  function downloadFile(content, filename) {
    var blob;
    if (content instanceof Blob) {
      blob = content;
    } else {
      blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    }
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }
  
  /**
   * 批量下载文件到用户电脑
   * 单个文件直接下载，多个文件打包成 ZIP 下载
   * @param {Array} results - 下载结果数组
   */
  async function downloadFilesToLocal(results) {
    var successResults = results.filter(function (r) { return r.success && r.content; });
    
    if (successResults.length === 0) {
      return;
    }
    
    // 单个文件直接下载
    if (successResults.length === 1) {
      updateDownloadProgress(1, 1, '正在下载: ' + successResults[0].filename);
      downloadFile(successResults[0].content, successResults[0].filename);
      updateDownloadProgress(1, 1, '下载完成');
      return;
    }
    
    // 多个文件打包成 ZIP 下载
    if (typeof JSZip === 'undefined') {
      // 如果 JSZip 未加载，回退到逐个下载
      for (var i = 0; i < successResults.length; i++) {
        var result = successResults[i];
        updateDownloadProgress(i + 1, successResults.length, '正在下载: ' + result.filename);
        downloadFile(result.content, result.filename);
        await new Promise(function (resolve) { setTimeout(resolve, 500); });
      }
      updateDownloadProgress(successResults.length, successResults.length, '下载完成');
      return;
    }
    
    updateDownloadProgress(0, successResults.length, '正在打包 ZIP 文件...');
    
    try {
      var zip = new JSZip();
      
      // 添加所有歌词文件到 ZIP
      for (var i = 0; i < successResults.length; i++) {
        var result = successResults[i];
        zip.file(result.filename, result.content);
        updateDownloadProgress(i + 1, successResults.length, '正在添加: ' + result.filename);
      }
      
      // 生成 ZIP 文件
      updateDownloadProgress(successResults.length, successResults.length, '正在生成 ZIP 文件...');
      var zipBlob = await zip.generateAsync({ 
        type: 'blob',
        compression: 'DEFLATE',
        compressionOptions: { level: 6 }
      });
      
      // 下载 ZIP 文件
      var timestamp = new Date().toISOString().slice(0, 10);
      var zipFilename = '歌词_' + timestamp + '_' + successResults.length + '首.zip';
      downloadFile(zipBlob, zipFilename);
      
      updateDownloadProgress(successResults.length, successResults.length, 'ZIP 下载完成');
    } catch (err) {
      console.error('ZIP 打包失败:', err);
      showToast('打包失败，将逐个下载');
      // 回退到逐个下载
      for (var i = 0; i < successResults.length; i++) {
        var result = successResults[i];
        updateDownloadProgress(i + 1, successResults.length, '正在下载: ' + result.filename);
        downloadFile(result.content, result.filename);
        await new Promise(function (resolve) { setTimeout(resolve, 500); });
      }
      updateDownloadProgress(successResults.length, successResults.length, '下载完成');
    }
  }
  
  /**
   * 打开批量下载模态框
   */
  function openBatchModal() {
    var checked = Array.from(document.querySelectorAll('.batch-check:checked'));
    if (checked.length === 0) { 
      showToast('请先勾选曲目'); 
      return; 
    }
    
    // 重置下载状态
    downloadState.isDownloading = false;
    downloadState.total = checked.length;
    downloadState.completed = 0;
    
    // 获取下载目录提示
    var downloadPathTip = '浏览器默认下载目录';
    var isMac = navigator.platform.toUpperCase().indexOf('MAC') >= 0;
    var isWin = navigator.platform.toUpperCase().indexOf('WIN') >= 0;
    if (isMac) {
      downloadPathTip = '~/Downloads（下载）';
    } else if (isWin) {
      downloadPathTip = 'C:\\Users\\用户名\\Downloads';
    }
    
    // 渲染待下载列表和进度区域
    modalList.innerHTML = '<div class="download-list-container">' +
      checked.map(function (cb) {
        var name = cb.dataset.name ? decodeAttr(cb.dataset.name) : '', 
            id = cb.dataset.id || '';
        return '<div class="modal-list-item">' +
          '<span class="item-name">' + escapeHtml(name) + '</span>' +
          '<span class="item-file">' + escapeHtml(id) + '</span>' +
          '</div>';
      }).join('') +
      '</div>' +
      '<div class="download-location-info">' +
        '<div class="download-location-label">保存位置</div>' +
        '<div class="download-location-path">' + downloadPathTip + '</div>' +
        '<div class="download-location-tip">多个文件将打包成 ZIP 下载 · 如需更改位置，请在浏览器设置中修改</div>' +
      '</div>' +
      '<div id="download-progress-area" class="download-progress-area hidden">' +
        '<div class="download-progress-header">' +
          '<span id="download-status" class="download-status">准备下载...</span>' +
          '<span id="download-progress" class="download-progress-count">0 / ' + checked.length + '</span>' +
        '</div>' +
        '<div class="download-progress-track">' +
          '<div id="download-progress-bar" class="download-progress-bar" style="width: 0%"></div>' +
        '</div>' +
      '</div>';
    
    modalOverlay.classList.remove('hidden');
    modalConfirm.disabled = false;
    modalConfirm.innerHTML = '开始下载';
    
    // 绑定确认下载事件
    modalConfirm.onclick = async function () {
      if (downloadState.isDownloading) return;
      
      downloadState.isDownloading = true;
      modalConfirm.disabled = true;
      modalConfirm.innerHTML = '<span class="btn-spinner"></span>下载中...';
      modalCancel.disabled = true;
      
      // 显示进度区域
      var progressArea = document.getElementById('download-progress-area');
      if (progressArea) progressArea.classList.remove('hidden');
      
      updateDownloadProgress(0, checked.length, '正在从网络获取歌词...');
      
      var items = checked.map(function (cb) {
        var name = cb.dataset.name ? decodeAttr(cb.dataset.name) : (cb.dataset.id || '').replace(/\.[^.]+$/, '');
        return { 
          name: name, 
          artist: '', 
          trackId: cb.dataset.id || '' 
        };
      });
      
      // 发送下载请求，要求返回歌词内容
      fetch(API + '/lyrics/download', { 
        method: 'POST', 
        headers: { 'Content-Type': 'application/json' }, 
        body: JSON.stringify({ items: items, returnContent: true }) 
      })
        .then(function (r) { return r.json(); })
        .then(async function (data) {
          var results = data.results || [];
          var ok = results.filter(function (r) { return r.success; }).length;
          var fail = results.filter(function (r) { return !r.success; }).length;
          
          if (ok > 0) {
            updateDownloadProgress(0, ok, '正在保存文件到下载目录...');
            // 下载文件到用户电脑
            await downloadFilesToLocal(results);
          } else {
            updateDownloadProgress(0, checked.length, '未获取到歌词');
          }
          
          showToast('成功 ' + ok + ' 首，失败 ' + fail + ' 首');
          
          // 恢复按钮状态
          modalConfirm.disabled = false;
          modalConfirm.innerHTML = '完成';
          modalCancel.disabled = false;
          downloadState.isDownloading = false;
          
          // 刷新列表
          btnRefresh.click();
          
          // 1.5秒后关闭模态框
          setTimeout(function () {
            modalOverlay.classList.add('hidden');
          }, 1500);
        })
        .catch(function (err) { 
          showToast('请求失败: ' + (err.message || '网络错误'));
          modalConfirm.disabled = false;
          modalConfirm.innerHTML = '重试';
          modalCancel.disabled = false;
          downloadState.isDownloading = false;
          updateDownloadProgress(0, checked.length, '下载失败，请重试');
        });
    };
  }

  // ========== 事件绑定 ==========
  
  // 播放/暂停按钮
  btnPlay.addEventListener('click', function () {
    if (!audio.src) { 
      if (tracks.length > 0) loadAndPlay(tracks[currentIndex >= 0 ? currentIndex : 0]); 
      return; 
    }
    if (audio.paused) { 
      audio.play(); 
      btnPlay.textContent = '❚❚'; 
    } else { 
      audio.pause(); 
      btnPlay.textContent = '▶'; 
    }
  });

  // 音频事件
  audio.addEventListener('play', function () { btnPlay.textContent = '❚❚'; });
  audio.addEventListener('pause', function () { btnPlay.textContent = '▶'; });
  audio.addEventListener('timeupdate', updateTime);
  audio.addEventListener('durationchange', updateTime);
  audio.addEventListener('ended', function () {
    if (tracks.length === 0) return;
    if (repeatMode) { 
      audio.currentTime = 0; 
      audio.play(); 
      return; 
    }
    playNext();
  });

  // 进度条拖动
  progress.addEventListener('input', function () {
    if (audio.duration) audio.currentTime = (progress.value / 100) * audio.duration;
    progress.style.setProperty('--progress', progress.value + '%');
  });

  // 音量控制
  if (volume) { 
    volume.addEventListener('input', function () { audio.volume = volume.value / 100; }); 
    audio.volume = volume.value / 100; 
  }

  // 上一首/下一首
  btnPrev.addEventListener('click', playPrev);
  btnNext.addEventListener('click', playNext);

  // 随机播放
  if (btnShuffle) {
    btnShuffle.addEventListener('click', function () { 
      shuffleMode = !shuffleMode; 
      this.classList.toggle('text-violet-600', shuffleMode); 
      showToast(shuffleMode ? '随机播放' : '顺序播放'); 
    });
  }

  // 单曲循环
  btnRepeat.addEventListener('click', function () { 
    repeatMode = !repeatMode; 
    this.classList.toggle('text-violet-600', repeatMode); 
    showToast(repeatMode ? '单曲循环' : '列表循环'); 
  });

  // 喜欢按钮
  if (btnLike) {
    btnLike.addEventListener('click', function () { 
      this.classList.toggle('text-rose-500'); 
      this.textContent = this.classList.contains('text-rose-500') ? '♥' : '♡'; 
      showToast(this.classList.contains('text-rose-500') ? '已喜欢' : '已取消'); 
    });
  }

  // 刷新列表
  btnRefresh.addEventListener('click', function () {
    fetch(API + '/tracks')
      .then(function (r) { return r.json(); })
      .then(function (data) {
        setTracks(data.tracks || []);
        if (tracks.length > 0 && currentIndex >= 0) loadAndPlay(tracks[currentIndex]);
      })
      .catch(function () { setTracks([]); });
  });

  // 批量下载
  btnBatchDownload.addEventListener('click', openBatchModal);
  modalClose.addEventListener('click', function () { modalOverlay.classList.add('hidden'); });
  modalCancel.addEventListener('click', function () { modalOverlay.classList.add('hidden'); });

  // ========== 初始化 ==========
  fetch(API + '/tracks')
    .then(function (r) { return r.json(); })
    .then(function (data) {
      setTracks(data.tracks || []);
      if (tracks.length > 0) loadAndPlay(tracks[0], false);
    })
    .catch(function () { setTracks([]); });

})();
