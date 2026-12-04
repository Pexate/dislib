<script>
    import Search from "./Search.svelte";
    import Navigation from "./Navigation.svelte";

    let { loggedIn = false } = $props();
</script>

<nav class="relative flex h-1 w-full items-center gap-1 border-b border-border bg-page px-0.5 after:pointer-events-none">
    <a href="/" class="flex h-full size-0.75 shrink-0 items-center">
        <img src="/temp/logo.png" alt="Logo" class="h-full w-auto object-contain" />
    </a>

    <div class="h-full flex flex-1 justify-center">
        <Navigation />
        <Search height="h-full" sides="border-x" class="max-w-xl" />
    </div>
    
    {#if loggedIn}
        <button
            type="button"
            aria-label="Open profile menu"
            class="flex size-0.75 shrink-0 items-center justify-center rounded-full border border-border bg-page text-content"
        >   
            <span class="material-symbols-outlined text-[28px]" aria-hidden="true">person</span>
        </button>
    {:else}
        <button
            type="button"
            class="h-full shrink-0 border-x border-border bg-page px-0.25 text-content"
        >
            Log in
        </button>
    {/if}
</nav>