<template>
  <n-config-provider :locale="zhCN" :date-locale="dateZhCN" :theme-overrides="themeOverrides">
    <n-message-provider>
      <n-dialog-provider>
        <router-view />
      </n-dialog-provider>
    </n-message-provider>
  </n-config-provider>
</template>

<script setup>
import { zhCN, dateZhCN } from 'naive-ui'

// 工业风主题：铁灰金属 + 警示橙点缀
const themeOverrides = {
  common: {
    primaryColor: '#E8871E',
    primaryColorHover: '#F09534',
    primaryColorPressed: '#C97312',
    primaryColorSuppl: '#F09534',
    infoColor: '#3A7CA5',
    successColor: '#3D8B5F',
    warningColor: '#E8871E',
    errorColor: '#C0392B',
    bodyColor: '#EFF1F3',
    cardColor: '#FFFFFF',
    borderRadius: '2px',
    fontSize: '14px',
    fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif",
    textColorBase: '#2B2F36'
  },
  Button: {
    fontWeight: '600',
    borderRadius: '2px'
  },
  Card: {
    borderRadius: '2px',
    borderColor: '#D8DCE0'
  },
  DataTable: {
    thColor: '#F4F5F6',
    tdColor: '#FFFFFF',
    borderColor: '#E4E7EA',
    thFontWeight: '600',
    thTextColor: '#4A5057'
  },
  Menu: {
    itemTextColorActive: '#E8871E',
    itemColorActive: 'rgba(232,135,30,0.10)',
    itemIconColorActive: '#E8871E',
    itemTextColorHover: '#2B2F36',
    itemIconColorHover: '#2B2F36'
  },
  Layout: {
    siderColor: '#23262B',
    headerColor: '#FFFFFF',
    bodyColor: '#EFF1F3',
    siderBorderColor: '#23262B'
  },
  Tag: {
    borderRadius: '2px'
  },
  Input: {
    borderRadius: '2px'
  },
  Select: {
    peers: { InternalSelection: { borderRadius: '2px' } }
  },
  DatePicker: {
    borderRadius: '2px'
  },
  Modal: {
    borderRadius: '4px'
  },
  Tabs: {
    tabBarColor: '#E8871E'
  }
}
</script>

<style>
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body, #app { height: 100%; }
body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC',
    'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;
  background: #EFF1F3;
  color: #2B2F36;
}
</style>
