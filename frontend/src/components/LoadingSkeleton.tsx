import { Grid, Skeleton } from "@mui/material";

export function LoadingSkeleton({ cards = 4, height = 110 }: { cards?: number; height?: number }) {
  return (
    <Grid container spacing={2.5} sx={{ mb: 3 }}>
      {Array.from({ length: cards }).map((_, idx) => (
        <Grid item xs={12} sm={6} md={3} key={idx}>
          <Skeleton variant="rounded" height={height} />
        </Grid>
      ))}
    </Grid>
  );
}
