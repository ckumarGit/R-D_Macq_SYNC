import click

@click.group()
def cli():
    """A group of commands for demonstration."""
    pass

@cli.command()
@click.argument('filename')
@click.option('--count', '-c', default=1, help='Number of times to write the message.')
@click.option('--message', '-m', prompt='Your message', help='The message to write to the file.')
@click.option('--format', '-f', type=click.Choice(['txt', 'json', 'csv']), default='txt', help='Format of the output file.')
@click.option('--verbose', '-v', is_flag=True, help='Enables verbose mode.')
def write(filename, count, message, format, verbose):
    """Write a message to a file multiple times."""
    if verbose:
        click.echo(f'Writing message to {filename} in {format} format {count} times.')

    with open(filename, 'w') as f:
        for _ in range(count):
            f.write(message + '\n')

    if verbose:
        click.echo(f'Finished writing to {filename}.')

@cli.command()
@click.argument('filename')
@click.option('--verbose', '-v', is_flag=True, help='Enables verbose mode.')
def read(filename, verbose):
    """Read and display the contents of a file."""
    if verbose:
        click.echo(f'Reading from {filename}.')

    try:
        with open(filename, 'r') as f:
            content = f.read()
            click.echo(content)
    except FileNotFoundError:
        click.echo(f'File {filename} not found.')

@cli.command()
@click.option('--name', '-n', prompt='Your name', help='Your name.')
@click.option('--age', '-a', prompt='Your age', type=int, help='Your age.')
@click.option('--verbose', '-v', is_flag=True, help='Enables verbose mode.')
def greet(name, age, verbose):
    """Greet the user."""
    if verbose:
        click.echo(f'Greeting {name}, who is {age} years old.')

    click.echo(f'Hello, {name}! You are {age} years old.')

if __name__ == '__main__':
    cli()

# python cli_demo.py write myfile.txt --count 3 --message "Hello, World!" --format txt --verbose
# python cli_demo.py read myfile.txt --verbose
# python cli_demo.py greet --name Alice --age 30 --verbose