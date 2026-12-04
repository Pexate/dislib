<script>
    import Search from "./Search.svelte";

    let { loggedIn = false } = $props();
</script>

<nav class="flex h-1 w-full items-center gap-0.5 border-b border-border bg-surface px-0.5">
    <a href="/" class="flex h-full size-0.75 shrink-0 items-center">
        <img src="/temp/logo.png" alt="Logo" class="h-full w-auto object-contain" />
    </a>

    <Search />
    
    {#if loggedIn}
        <button
            type="button"
            aria-label="Open profile menu"
            class="flex size-0.75 shrink-0 items-center justify-center rounded-full border border-border bg-page text-muted"
        >   
            <span class="material-symbols-outlined text-[28px]" aria-hidden="true">person</span>
        </button>
    {:else}
        <button
            type="button"
            class="h-full shrink-0 border border-border bg-accent px-0.25 text-content"
        >
            Log in
        </button>
    {/if}
</nav>