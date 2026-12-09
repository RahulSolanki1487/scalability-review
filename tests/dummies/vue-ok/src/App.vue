<template>
  <ul>
    <li v-for="i in items" :key="i.id">{{ i.name }} {{ when(i.createdAt) }}</li>
  </ul>
</template>

<script>
import { format } from 'date-fns';

export default {
  data() {
    return { items: [] };
  },
  mounted() {
    this.source = new EventSource('/api/items/stream?limit=50');
    this.source.onmessage = (event) => { this.items = JSON.parse(event.data); };
  },
  beforeUnmount() {
    this.source.close();
  },
  methods: {
    when(date) {
      return format(new Date(date), 'PP');
    },
  },
};
</script>
