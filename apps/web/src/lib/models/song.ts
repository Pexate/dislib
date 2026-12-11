export class Song {
    constructor(
        public id: number,
        public title: string,
        public artistId: number,
        public albumId: number,
        public durationSeconds: number
    ) {

    }

    get durationDisplay() {
        const minutes = Math.floor(this.durationSeconds / 60);
        const seconds = this.durationSeconds % 60;
        return `${minutes}:${seconds.toString().padStart(2, "0")}`;
    }
}