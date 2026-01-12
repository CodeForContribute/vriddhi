import React from 'react';
import { render, screen } from '@testing-library/react';
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  CardFooter,
} from '@/components/ui/card';

describe('Card Component', () => {
  it('renders card with all sub-components', () => {
    render(
      <Card>
        <CardHeader>
          <CardTitle>Test Title</CardTitle>
          <CardDescription>Test Description</CardDescription>
        </CardHeader>
        <CardContent>Test Content</CardContent>
        <CardFooter>Test Footer</CardFooter>
      </Card>
    );

    expect(screen.getByText('Test Title')).toBeInTheDocument();
    expect(screen.getByText('Test Description')).toBeInTheDocument();
    expect(screen.getByText('Test Content')).toBeInTheDocument();
    expect(screen.getByText('Test Footer')).toBeInTheDocument();
  });

  it('applies custom className to Card', () => {
    render(<Card className="custom-class">Content</Card>);

    const card = screen.getByText('Content').closest('div');
    expect(card).toHaveClass('custom-class');
    expect(card).toHaveClass('rounded-lg');
  });

  it('renders CardTitle as h3 by default', () => {
    render(
      <Card>
        <CardHeader>
          <CardTitle>Title</CardTitle>
        </CardHeader>
      </Card>
    );

    expect(screen.getByRole('heading', { level: 3 })).toBeInTheDocument();
  });

  it('applies proper spacing to CardHeader', () => {
    render(
      <Card>
        <CardHeader data-testid="header">
          <CardTitle>Title</CardTitle>
        </CardHeader>
      </Card>
    );

    expect(screen.getByTestId('header')).toHaveClass('p-6');
  });

  it('applies proper styling to CardDescription', () => {
    render(
      <Card>
        <CardHeader>
          <CardDescription data-testid="desc">Description</CardDescription>
        </CardHeader>
      </Card>
    );

    expect(screen.getByTestId('desc')).toHaveClass('text-muted-foreground');
  });
});
